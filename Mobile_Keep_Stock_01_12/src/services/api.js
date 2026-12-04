import axios from 'axios';

import { lerSessao } from './sessao';

//para ver o ip local, abra o PowerShell, digite "ipconfig" e use o "Endereço IPv4"
//a porta 5001 é a do app.py do sistema web
export const API_URL = 'http://10.135.60.40:5001/api'; // Substitua pelo seu IP Local

const api = axios.create({
  baseURL: API_URL,
  timeout: 15000,
});

// Envia o token do login em todas as requisições
api.interceptors.request.use((config) => {
  const usuario = lerSessao();

  if (usuario && usuario.token) {
    config.headers.Authorization = `Bearer ${usuario.token}`;
  }

  return config;
});

export function mensagemErro(erro) {
  if (erro.response && erro.response.data && erro.response.data.erro) {
    return erro.response.data.erro;
  }

  if (erro.request && !erro.response) {
    return 'Não foi possível conectar ao servidor. Verifique o endereço da API em src/services/api.js.';
  }

  return erro.message || 'Erro inesperado.';
}

api.interceptors.response.use(
  (resposta) => resposta,
  (erro) => {
    const novoErro = new Error(mensagemErro(erro));
    novoErro.status = erro.response ? erro.response.status : null;
    return Promise.reject(novoErro);
  }
);

export default api;
