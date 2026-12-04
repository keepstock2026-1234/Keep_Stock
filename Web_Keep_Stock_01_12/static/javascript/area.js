// Visualização 3D do estoque
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const container = document.getElementById('cena_3d');
const tooltip = document.getElementById('tooltip_3d');
const painelDetalhes = document.getElementById('detalhes_3d');
const painelResumo = document.getElementById('resumo_3d');
const seletorArea = document.getElementById('seletor_area_3d');

// Medidas usadas para montar a cena
const LARGURA_PRATELEIRA = 4;
const PROFUNDIDADE_PRATELEIRA = 1;
const ANDARES_PADRAO = 4;
const ALTURA_ANDAR = 0.8;
const ESPACO_ENTRE_PRATELEIRAS = 2.4;
const ESPACO_ENTRE_AREAS = 3;
const TAMANHO_CAIXA = 0.5;
const CAIXAS_POR_ANDAR = 6;

const CORES = {
    normal: 0x148577,
    atencao: 0xe0a100,
    baixo: 0xdc3545,
    piso: 0xe8f1ef,
    bordaPiso: 0x148577,
    prateleira: 0x8a9a97,
    sensorAdequado: 0x18c7b3,
    sensorFora: 0xdc3545,
    sensorSemLeitura: 0x9e9e9e
};

// Cena, câmera e renderizadores
const cena = new THREE.Scene();
cena.background = new THREE.Color(0xf5f9f8);

const camera = new THREE.PerspectiveCamera(50, container.clientWidth / container.clientHeight, 0.1, 500);

const renderizador = new THREE.WebGLRenderer({ antialias: true });
renderizador.setPixelRatio(window.devicePixelRatio);
renderizador.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderizador.domElement);

const renderizadorRotulos = new CSS2DRenderer();
renderizadorRotulos.setSize(container.clientWidth, container.clientHeight);
renderizadorRotulos.domElement.className = 'rotulos-3d';
container.appendChild(renderizadorRotulos.domElement);

const controles = new OrbitControls(camera, renderizadorRotulos.domElement);
controles.enableDamping = true;
controles.maxPolarAngle = Math.PI / 2.1;

cena.add(new THREE.HemisphereLight(0xffffff, 0xb0c4c0, 1.2));
const luz = new THREE.DirectionalLight(0xffffff, 1.4);
luz.position.set(15, 25, 10);
cena.add(luz);

const grupoEstoque = new THREE.Group();
cena.add(grupoEstoque);

let objetosInterativos = [];
let objetoDestacado = null;

function corDoProduto(produto) {
    if (produto.quantidade <= produto.minima) return CORES.baixo;
    if (produto.quantidade <= produto.minima * 1.5) return CORES.atencao;
    return CORES.normal;
}

function corDoSensor(sensor) {
    if (sensor.situacao === 'Fora da faixa') return CORES.sensorFora;
    if (sensor.situacao === 'Sem leitura') return CORES.sensorSemLeitura;
    return CORES.sensorAdequado;
}

function criarRotulo(texto, classe) {
    const elemento = document.createElement('div');
    elemento.className = classe;
    elemento.textContent = texto;
    return new CSS2DObject(elemento);
}

function limparCena() {
    // Remove os objetos da cena anterior
    grupoEstoque.traverse(function (objeto) {
        if (objeto.geometry) objeto.geometry.dispose();
        if (objeto.material) objeto.material.dispose();
        if (objeto.isCSS2DObject) objeto.element.remove();
    });
    grupoEstoque.clear();
    objetosInterativos = [];
    objetoDestacado = null;
}

function montarPrateleira(numero, andares) {
    const prateleira = new THREE.Group();
    const material = new THREE.MeshStandardMaterial({ color: CORES.prateleira });
    const alturaTotal = andares * ALTURA_ANDAR;

    // Colunas nos quatro cantos
    const geometriaColuna = new THREE.BoxGeometry(0.08, alturaTotal, 0.08);
    [-1, 1].forEach(function (ladoX) {
        [-1, 1].forEach(function (ladoZ) {
            const coluna = new THREE.Mesh(geometriaColuna, material);
            coluna.position.set(ladoX * LARGURA_PRATELEIRA / 2, alturaTotal / 2, ladoZ * PROFUNDIDADE_PRATELEIRA / 2);
            prateleira.add(coluna);
        });
    });

    // Tábua de cada andar
    const geometriaTabua = new THREE.BoxGeometry(LARGURA_PRATELEIRA, 0.05, PROFUNDIDADE_PRATELEIRA);
    for (let andar = 0; andar < andares; andar++) {
        const tabua = new THREE.Mesh(geometriaTabua, material);
        tabua.position.y = andar * ALTURA_ANDAR + 0.05;
        prateleira.add(tabua);
    }

    const rotulo = criarRotulo('P' + numero, 'rotulo-prateleira');
    rotulo.position.set(-LARGURA_PRATELEIRA / 2 - 0.4, alturaTotal / 2, 0);
    prateleira.add(rotulo);

    return prateleira;
}

function posicaoValida(valor, total) {
    const numero = parseInt(valor, 10);
    return numero >= 1 && numero <= total ? numero - 1 : null;
}

function distribuirProdutos(produtos, andares) {
    // Produto com andar definido vai para o andar dele; os demais ocupam os espaços livres
    const porAndar = [];
    for (let i = 0; i < andares; i++) porAndar.push([]);
    const semLugar = [];

    produtos.forEach(function (produto) {
        const andar = posicaoValida(produto.andar, andares);
        if (andar !== null && porAndar[andar].length < CAIXAS_POR_ANDAR) {
            porAndar[andar].push(produto);
        } else {
            semLugar.push(produto);
        }
    });

    let naoExibidos = 0;
    semLugar.forEach(function (produto) {
        const andarLivre = porAndar.findIndex(function (lista) { return lista.length < CAIXAS_POR_ANDAR; });
        if (andarLivre === -1) {
            naoExibidos++;
        } else {
            porAndar[andarLivre].push(produto);
        }
    });

    return { porAndar: porAndar, naoExibidos: naoExibidos };
}

function montarSensor(sensor, area, alturaTotal, posicaoNaPrateleira) {
    // Caixinha presa na coluna da frente da prateleira, com o nome do sensor
    const caixa = new THREE.Mesh(
        new THREE.BoxGeometry(0.3, 0.22, 0.14),
        new THREE.MeshStandardMaterial({ color: corDoSensor(sensor), emissive: corDoSensor(sensor), emissiveIntensity: 0.25 })
    );
    caixa.position.set(LARGURA_PRATELEIRA / 2 + 0.17, alturaTotal - 0.25 - posicaoNaPrateleira * 0.45, PROFUNDIDADE_PRATELEIRA / 2);
    caixa.userData = { tipo: 'sensor', sensor: sensor, area: area };

    const temperatura = sensor.temperatura !== null ? ' | ' + Number(sensor.temperatura).toFixed(1) + ' °C' : '';
    const rotulo = criarRotulo(sensor.nome + temperatura, 'rotulo-sensor' + (sensor.situacao === 'Fora da faixa' ? ' fora-da-faixa' : ''));
    rotulo.position.set(0, 0.28, 0);
    caixa.add(rotulo);

    return caixa;
}

function montarArea(area) {
    const grupoArea = new THREE.Group();
    const quantidadePrateleiras = Math.max(1, area.prateleiras || ANDARES_PADRAO);
    const andares = Math.max(1, area.andares || ANDARES_PADRAO);
    const alturaTotal = andares * ALTURA_ANDAR;
    const largura = LARGURA_PRATELEIRA + 2.4;
    const profundidade = quantidadePrateleiras * ESPACO_ENTRE_PRATELEIRAS + 1;

    // Piso da área
    const piso = new THREE.Mesh(
        new THREE.BoxGeometry(largura, 0.1, profundidade),
        new THREE.MeshStandardMaterial({ color: CORES.piso })
    );
    piso.position.y = -0.05;
    grupoArea.add(piso);

    const borda = new THREE.LineSegments(
        new THREE.EdgesGeometry(piso.geometry),
        new THREE.LineBasicMaterial({ color: CORES.bordaPiso })
    );
    borda.position.copy(piso.position);
    grupoArea.add(borda);

    const rotuloArea = criarRotulo(area.nome + (area.codigo ? ' (' + area.codigo + ')' : ''), 'rotulo-area');
    rotuloArea.position.set(0, alturaTotal + 0.8, -profundidade / 2);
    grupoArea.add(rotuloArea);

    // Separa os produtos e os sensores pela prateleira do cadastro
    const produtosPorPrateleira = [];
    const sensoresPorPrateleira = [];
    for (let i = 0; i < quantidadePrateleiras; i++) {
        produtosPorPrateleira.push([]);
        sensoresPorPrateleira.push([]);
    }
    area.produtos.forEach(function (produto, indice) {
        const posicao = posicaoValida(produto.prateleira, quantidadePrateleiras);
        produtosPorPrateleira[posicao !== null ? posicao : indice % quantidadePrateleiras].push(produto);
    });
    area.sensores.forEach(function (sensor, indice) {
        const posicao = posicaoValida(sensor.prateleira, quantidadePrateleiras);
        sensoresPorPrateleira[posicao !== null ? posicao : indice % quantidadePrateleiras].push(sensor);
    });

    let naoExibidos = 0;
    const geometriaCaixa = new THREE.BoxGeometry(TAMANHO_CAIXA, TAMANHO_CAIXA, TAMANHO_CAIXA);
    const espacoCaixa = LARGURA_PRATELEIRA / CAIXAS_POR_ANDAR;

    produtosPorPrateleira.forEach(function (produtos, indicePrateleira) {
        const prateleira = montarPrateleira(indicePrateleira + 1, andares);
        prateleira.position.z = -profundidade / 2 + 1 + indicePrateleira * ESPACO_ENTRE_PRATELEIRAS;
        grupoArea.add(prateleira);

        const distribuicao = distribuirProdutos(produtos, andares);
        naoExibidos += distribuicao.naoExibidos;

        distribuicao.porAndar.forEach(function (produtosDoAndar, andar) {
            produtosDoAndar.forEach(function (produto, coluna) {
                const caixa = new THREE.Mesh(
                    geometriaCaixa,
                    new THREE.MeshStandardMaterial({ color: corDoProduto(produto) })
                );
                caixa.position.set(
                    -LARGURA_PRATELEIRA / 2 + espacoCaixa / 2 + coluna * espacoCaixa,
                    andar * ALTURA_ANDAR + 0.08 + TAMANHO_CAIXA / 2,
                    0
                );
                caixa.userData = { tipo: 'produto', produto: produto, area: area, prateleira: indicePrateleira + 1, andar: andar + 1 };
                prateleira.add(caixa);
                objetosInterativos.push(caixa);
            });
        });

        sensoresPorPrateleira[indicePrateleira].forEach(function (sensor, posicao) {
            const caixaSensor = montarSensor(sensor, area, alturaTotal, posicao);
            prateleira.add(caixaSensor);
            objetosInterativos.push(caixaSensor);
        });
    });

    return { grupo: grupoArea, largura: largura, profundidade: profundidade, naoExibidos: naoExibidos };
}

function enquadrarCamera() {
    const caixa = new THREE.Box3().setFromObject(grupoEstoque);
    const centro = caixa.getCenter(new THREE.Vector3());
    const tamanho = caixa.getSize(new THREE.Vector3());
    const distancia = Math.max(tamanho.x, tamanho.z, 8) * 1.1;

    controles.target.copy(centro);
    camera.position.set(centro.x + distancia * 0.6, distancia * 0.75, centro.z + distancia);
    camera.updateProjectionMatrix();
    controles.update();
}

function montarResumo(areas, naoExibidos) {
    const produtos = areas.reduce(function (lista, area) { return lista.concat(area.produtos); }, []);
    const sensores = areas.reduce(function (lista, area) { return lista.concat(area.sensores); }, []);
    const baixos = produtos.filter(function (produto) { return produto.quantidade <= produto.minima; }).length;
    const foraDaFaixa = sensores.filter(function (sensor) { return sensor.situacao === 'Fora da faixa'; }).length;

    painelResumo.innerHTML = '';
    const linhas = [
        ['Áreas', areas.length],
        ['Produtos posicionados', produtos.length],
        ['Com estoque baixo', baixos],
        ['Sensores', sensores.length],
        ['Sensores fora da faixa', foraDaFaixa]
    ];
    if (naoExibidos) linhas.push(['Sem espaço na prateleira', naoExibidos]);

    const lista = document.createElement('ul');
    lista.className = 'lista-simples mb-3';
    linhas.forEach(function (linha) {
        const item = document.createElement('li');
        const nome = document.createElement('span');
        nome.textContent = linha[0];
        const valor = document.createElement('strong');
        valor.textContent = linha[1];
        item.appendChild(nome);
        item.appendChild(valor);
        lista.appendChild(item);
    });
    painelResumo.appendChild(lista);
}

function montarCena(idArea) {
    limparCena();
    painelDetalhes.style.display = 'none';

    const areas = idArea
        ? dadosAreas3d.filter(function (area) { return area.id_area === idArea; })
        : dadosAreas3d;

    // Coloca as áreas lado a lado
    const colunas = Math.max(1, Math.ceil(Math.sqrt(areas.length)));
    let naoExibidos = 0;
    let x = 0;
    let z = 0;
    let maiorProfundidadeLinha = 0;

    areas.forEach(function (area, indice) {
        const montada = montarArea(area);
        if (indice > 0 && indice % colunas === 0) {
            x = 0;
            z += maiorProfundidadeLinha + ESPACO_ENTRE_AREAS;
            maiorProfundidadeLinha = 0;
        }
        montada.grupo.position.set(x + montada.largura / 2, 0, z + montada.profundidade / 2);
        grupoEstoque.add(montada.grupo);

        x += montada.largura + ESPACO_ENTRE_AREAS;
        maiorProfundidadeLinha = Math.max(maiorProfundidadeLinha, montada.profundidade);
        naoExibidos += montada.naoExibidos;
    });

    montarResumo(areas, naoExibidos);
    enquadrarCamera();
}

// Seleção com o mouse

const raio = new THREE.Raycaster();
const ponteiro = new THREE.Vector2();

function objetoSobPonteiro(evento) {
    const limites = renderizador.domElement.getBoundingClientRect();
    ponteiro.x = ((evento.clientX - limites.left) / limites.width) * 2 - 1;
    ponteiro.y = -((evento.clientY - limites.top) / limites.height) * 2 + 1;
    raio.setFromCamera(ponteiro, camera);
    const encontrados = raio.intersectObjects(objetosInterativos, false);
    return encontrados.length ? encontrados[0].object : null;
}

function textoDoObjeto(objeto) {
    const dados = objeto.userData;
    if (dados.tipo === 'produto') {
        return dados.produto.nome + ' | ' + dados.produto.quantidade + ' un. | Prateleira ' + dados.prateleira + ', andar ' + dados.andar;
    }
    const temperatura = dados.sensor.temperatura !== null ? dados.sensor.temperatura + ' °C' : '-- °C';
    const umidade = dados.sensor.umidade !== null ? dados.sensor.umidade + ' %' : '-- %';
    return 'Sensor ' + dados.sensor.nome + ' | ' + temperatura + ' | ' + umidade;
}

function destacar(objeto) {
    if (objetoDestacado === objeto) return;
    if (objetoDestacado && objetoDestacado.userData.tipo === 'produto') {
        objetoDestacado.material.emissive.setHex(0x000000);
    }
    objetoDestacado = objeto;
    if (objeto && objeto.userData.tipo === 'produto') {
        objeto.material.emissive.setHex(0x333333);
    }
}

function adicionarLinha(lista, nome, valor) {
    const item = document.createElement('li');
    const rotulo = document.createElement('span');
    rotulo.textContent = nome;
    const conteudo = document.createElement('strong');
    conteudo.textContent = valor;
    item.appendChild(rotulo);
    item.appendChild(conteudo);
    lista.appendChild(item);
}

function mostrarDetalhes(objeto) {
    const dados = objeto.userData;
    painelDetalhes.innerHTML = '';

    const titulo = document.createElement('h4');
    const lista = document.createElement('ul');
    lista.className = 'lista-simples';

    if (dados.tipo === 'produto') {
        titulo.textContent = dados.produto.nome;
        adicionarLinha(lista, 'Área', dados.area.nome);
        adicionarLinha(lista, 'Prateleira', 'P' + dados.prateleira);
        adicionarLinha(lista, 'Andar', dados.andar);
        adicionarLinha(lista, 'Quantidade atual', dados.produto.quantidade);
        adicionarLinha(lista, 'Quantidade mínima', dados.produto.minima);
    } else {
        titulo.textContent = 'Sensor ' + dados.sensor.nome;
        adicionarLinha(lista, 'Área', dados.area.nome);
        adicionarLinha(lista, 'Temperatura', dados.sensor.temperatura !== null ? dados.sensor.temperatura + ' °C' : '--');
        adicionarLinha(lista, 'Umidade', dados.sensor.umidade !== null ? dados.sensor.umidade + ' %' : '--');
        adicionarLinha(lista, 'Situação', dados.sensor.situacao);
    }

    painelDetalhes.appendChild(titulo);
    painelDetalhes.appendChild(lista);

    if (dados.tipo === 'produto') {
        const link = document.createElement('a');
        link.className = 'btn btn-success btn-sm w-100 mt-3';
        link.href = urlProdutos3d + '?q=' + encodeURIComponent(dados.produto.nome);
        link.textContent = 'Abrir produto';
        painelDetalhes.appendChild(link);
    }

    painelDetalhes.style.display = 'block';
}

renderizadorRotulos.domElement.addEventListener('pointermove', function (evento) {
    const objeto = objetoSobPonteiro(evento);
    destacar(objeto);
    if (objeto) {
        const limites = container.getBoundingClientRect();
        tooltip.textContent = textoDoObjeto(objeto);
        tooltip.style.left = (evento.clientX - limites.left + 14) + 'px';
        tooltip.style.top = (evento.clientY - limites.top + 14) + 'px';
        tooltip.style.display = 'block';
        container.style.cursor = 'pointer';
    } else {
        tooltip.style.display = 'none';
        container.style.cursor = 'grab';
    }
});

renderizadorRotulos.domElement.addEventListener('click', function (evento) {
    const objeto = objetoSobPonteiro(evento);
    if (objeto) mostrarDetalhes(objeto);
});

// Ajusta a cena ao redimensionar a tela
new ResizeObserver(function () {
    const largura = container.clientWidth;
    const altura = container.clientHeight;
    camera.aspect = largura / altura;
    camera.updateProjectionMatrix();
    renderizador.setSize(largura, altura);
    renderizadorRotulos.setSize(largura, altura);
}).observe(container);

seletorArea.addEventListener('change', function () {
    montarCena(parseInt(this.value, 10) || null);
});

function animar() {
    requestAnimationFrame(animar);
    controles.update();
    renderizador.render(cena, camera);
    renderizadorRotulos.render(cena, camera);
}

montarCena(areaSelecionada3d);
animar();
