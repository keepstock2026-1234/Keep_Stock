import api from './api';
import { limparSessao, lerSessao, salvarSessao } from './sessao';
import { Validator } from './validator';

// ROTAS DE USUÁRIOS (LOGIN E CADASTRO)
// Espelha /cadastrar_user, /login, /logout e /usuario/alterar_senha do sistema web

export async function cadastrarUsuario(dados) {
  const nome = (dados.nome || '').trim();
  const email = (dados.email || '').trim().toLowerCase();
  const cpf = (dados.cpf || '').replace(/\D/g, '');
  const senha = dados.senha;



  // Validações Básicas de Presença
  //nome
  const erroNome = Validator.required(nome, 'Nome');
  if (erroNome) throw new Error(erroNome);
  if (!Validator.validarNome(nome)) {
    throw new Error('O nome deve ter entre 1 e 120 caracteres.');
  }

  //senha
  if (!senha || senha.length < 6) {
    throw new Error('A senha deve ter no mínimo 6 caracteres.');
  }

  //e-mail
  const erroEmail = Validator.required(email, 'E-mail') || Validator.email(email, 'E-mail');
  if (erroEmail) throw new Error(erroEmail);

  //cpf
  if (!cpf || cpf.length !== 11) {
    throw new Error('CPF inválido.');
  }



  // O servidor valida o e-mail e o CPF e grava no banco
  const { data } = await api.post('/cadastrar_user', { nome, email, cpf, senha });

  return { mensagem: data.mensagem || 'Cadastro realizado com sucesso!' };
}

export async function login(email, senha) {
  const emailLogin = (email || '').trim().toLowerCase();

  if (!emailLogin || !senha) {
    throw new Error('E-mail e senha são obrigatórios.');
  }

  const { data } = await api.post('/login', { email: emailLogin, senha });



  // Guarda os dados do usuário logado
  const logado = {
    id: data.id,
    nome: data.nome,
    email: data.email,
    token: data.token,
  };

  salvarSessao(logado);

  return logado;
}





//Método de logout
export async function logout() {
  limparSessao();
}

// Usada pelas telas para saber quem está logado e preencher o id_usuario dos registros
export async function usuarioLogado() {
  return lerSessao();
}





//validação de nova senha
export async function alterarSenha(idUsuario, senhaAtual, novaSenha, confirmarSenha) {
  if (!senhaAtual || !novaSenha) {
    throw new Error('Preencha a senha atual e a nova senha.');
  }
  if (novaSenha !== confirmarSenha) {
    throw new Error('A nova senha e a confirmação não coincidem.');
  }
  if (novaSenha.length < 6) {
    throw new Error('A nova senha deve ter no mínimo 6 caracteres.');
  }

  const { data } = await api.post('/usuario/alterar_senha', {
    senha_atual: senhaAtual,
    nova_senha: novaSenha,
    confirmar_senha: confirmarSenha,
  });

  return { mensagem: data.mensagem || 'Senha alterada com sucesso.' };
}
