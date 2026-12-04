import { File } from 'expo-file-system';

import { API_URL } from './api';
import { lerSessao } from './sessao';

// Upload e remoção de imagens (espelha services/imagem_storage.py do sistema web)

export const BUCKET = 'Produtos';
export const BUCKET_CLIENTES = 'Clientes';
export const BUCKET_FORNECEDORES = 'Fornecedores';

const TIPOS_PERMITIDOS = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
};

function extrairExtensao(uri) {
  const caminho = uri.split('?')[0];
  const posicao = caminho.lastIndexOf('.');

  return posicao === -1 ? '' : caminho.slice(posicao).toLowerCase();
}

// Recebe a imagem no formato devolvido pelo seletor de imagens: { uri }
export async function uploadImagem(arquivo, bucket = BUCKET) {
  if (!arquivo || !arquivo.uri) return null;

  const extensao = extrairExtensao(arquivo.uri);
  const contentType = TIPOS_PERMITIDOS[extensao];

  // Formatos permitidos
  if (!contentType) {
    throw new Error('Formato de imagem não permitido. Use JPEG, PNG ou WEBP.');
  }

  const arquivoBytes = await new File(arquivo.uri).bytes();
  const usuario = lerSessao();

  const resposta = await fetch(
    `${API_URL}/imagem/upload?bucket=${encodeURIComponent(bucket)}&extensao=${encodeURIComponent(extensao)}`,
    {
      method: 'POST',
      headers: {
        'Content-Type': contentType,
        Authorization: usuario && usuario.token ? `Bearer ${usuario.token}` : '',
      },
      body: arquivoBytes,
    }
  );

  const dados = await resposta.json().catch(() => ({}));

  if (!resposta.ok) {
    throw new Error(dados.erro || 'Não foi possível enviar a imagem.');
  }

  return dados.url;
}

// A imagem fica salva no banco junto com o registro, então não há arquivo para apagar
export async function deletarImagem() {}
