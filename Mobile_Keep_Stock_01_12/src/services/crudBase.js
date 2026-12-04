import api from './api';

// CRUD genérico das tabelas pela API do sistema web
export function criarCrud(tabela, chavePrimaria) {
  return {
    tabela,

    chavePrimaria,

    async findAll(orderBy = chavePrimaria) {
      const { data } = await api.get(`/${tabela}`, {
        params: { order_by: orderBy },
      });

      return data || [];
    },

    async findById(id) {
      try {
        const { data } = await api.get(`/${tabela}/${id}`);

        return data || null;
      } catch (erro) {
        if (erro.status === 404) return null;

        throw erro;
      }
    },

    async insert(dados) {
      const { data } = await api.post(`/${tabela}`, dados);

      return data;
    },

    async update(id, dados) {
      const { data } = await api.put(`/${tabela}/${id}`, dados);

      return data;
    },

    async delete(id) {
      const { data } = await api.delete(`/${tabela}/${id}`);

      return data;
    },

    // Conta registros por um campo, usado nas verificações de vínculo antes de excluir
    async contarPor(campo, valor) {
      const { data } = await api.get(`/${tabela}/contar`, {
        params: { campo, valor },
      });

      return data.total || 0;
    },
  };
}
