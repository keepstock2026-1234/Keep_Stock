import api from './api';

// ROTAS DE SENSORES

// Sensores com a última leitura
export async function listarSensores() {
  const { data } = await api.get('/sensores/resumo');

  return data || [];
}

// Últimas leituras de um sensor
export async function listarLeiturasSensor(idSensor, limite = 20) {
  const { data } = await api.get(`/sensores/${idSensor}/leituras`, {
    params: { limite },
  });

  return data.leituras || [];
}
