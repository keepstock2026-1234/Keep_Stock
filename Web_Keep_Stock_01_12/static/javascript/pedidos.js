// Itens do pedido nos formulários de adicionar e editar

function formatarMoeda(valor) {
    return 'R$ ' + Number(valor || 0).toFixed(2).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

function atualizarTotalPedido(prefixo) {
    const linhas = document.querySelectorAll('#itens_' + prefixo + ' .linha-item-pedido');
    let total = 0;

    linhas.forEach(function (linha) {
        const quantidade = parseFloat(linha.querySelector('[name="item_quantidade"]').value) || 0;
        const preco = parseFloat(linha.querySelector('[name="item_preco"]').value) || 0;
        total += quantidade * preco;
    });

    document.getElementById('total_' + prefixo).textContent = formatarMoeda(total);
}

function adicionarItemPedido(prefixo, item, bloqueado) {
    const modelo = document.getElementById('modelo_item_pedido');
    const linha = modelo.content.firstElementChild.cloneNode(true);
    const produto = linha.querySelector('[name="item_produto"]');
    const quantidade = linha.querySelector('[name="item_quantidade"]');
    const preco = linha.querySelector('[name="item_preco"]');

    if (item) {
        produto.value = item.id_produto;
        quantidade.value = item.quantidade;
        preco.value = item.preco_unitario;
    }

    // Preenche o preço de venda do produto escolhido
    produto.addEventListener('change', function () {
        const opcao = produto.options[produto.selectedIndex];
        if (opcao && opcao.dataset.preco) {
            preco.value = opcao.dataset.preco;
        }
        atualizarTotalPedido(prefixo);
    });

    quantidade.addEventListener('input', function () { atualizarTotalPedido(prefixo); });
    preco.addEventListener('input', function () { atualizarTotalPedido(prefixo); });

    if (bloqueado) {
        linha.querySelectorAll('select, input, button').forEach(function (campo) {
            campo.disabled = true;
        });
    }

    document.getElementById('itens_' + prefixo).appendChild(linha);
    atualizarTotalPedido(prefixo);
}

function removerItemPedido(botao) {
    const linha = botao.closest('.linha-item-pedido');
    const container = linha.parentElement;
    linha.remove();
    atualizarTotalPedido(container.id.replace('itens_', ''));
}

function preencherItensPedido(prefixo, itens, bloqueado) {
    document.getElementById('itens_' + prefixo).innerHTML = '';
    itens.forEach(function (item) {
        adicionarItemPedido(prefixo, item, bloqueado);
    });
    atualizarTotalPedido(prefixo);
}
