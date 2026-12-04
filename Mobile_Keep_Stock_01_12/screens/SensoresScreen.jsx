import React, { useCallback, useState } from 'react';

import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ScrollView,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';

import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect } from '@react-navigation/native';

import { listarLeiturasSensor, listarSensores } from '../src/services/sensores';

// Atualiza a cada 1 minuto
const INTERVALO_ATUALIZACAO = 60000;

const formatarDataHora = (valor) => {
  if (!valor) return '-';

  const data = new Date(valor);
  if (Number.isNaN(data.getTime())) return valor;

  const doisDigitos = (numero) => String(numero).padStart(2, '0');

  return `${doisDigitos(data.getDate())}/${doisDigitos(data.getMonth() + 1)} ${doisDigitos(data.getHours())}:${doisDigitos(data.getMinutes())}`;
};

const formatarValor = (valor, casas) =>
  valor === null || valor === undefined ? '--' : Number(valor).toFixed(casas);

const corDaSituacao = (situacao) => {
  switch (situacao) {
    case 'Adequada':
      return '#22C55E';
    case 'Fora da faixa':
      return '#EF4444';
    default:
      return '#94A3B8';
  }
};

export default function SensoresScreen() {
  const [sensores, setSensores] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [atualizando, setAtualizando] = useState(false);
  const [mensagem, setMensagem] = useState('');
  const [expandidoId, setExpandidoId] = useState(null);
  const [leituras, setLeituras] = useState([]);
  const [carregandoLeituras, setCarregandoLeituras] = useState(false);

  const carregar = useCallback(async () => {
    try {
      setSensores(await listarSensores());
      setMensagem('');
    } catch (erro) {
      setMensagem(erro.message);
    } finally {
      setCarregando(false);
      setAtualizando(false);
    }
  }, []);

  // Recarrega os dados ao abrir a tela
  useFocusEffect(
    useCallback(() => {
      carregar();
      const temporizador = setInterval(carregar, INTERVALO_ATUALIZACAO);

      return () => clearInterval(temporizador);
    }, [carregar])
  );

  function atualizarManual() {
    setAtualizando(true);
    carregar();
  }

  async function alternarSensor(idSensor) {
    if (expandidoId === idSensor) {
      setExpandidoId(null);
      return;
    }

    setExpandidoId(idSensor);
    setLeituras([]);
    setCarregandoLeituras(true);

    try {
      setLeituras(await listarLeiturasSensor(idSensor, 10));
    } catch (erro) {
      setMensagem(erro.message);
    } finally {
      setCarregandoLeituras(false);
    }
  }

  const foraDaFaixa = sensores.filter((sensor) => sensor.situacao === 'Fora da faixa').length;

  return (
    <ScrollView
      style={styles.container}
      showsVerticalScrollIndicator={false}
      refreshControl={
        <RefreshControl refreshing={atualizando} onRefresh={atualizarManual} colors={['#148577']} />
      }
    >
      {/* HEADER */}

      <View style={styles.header}>
        <View>
          <Text style={styles.title}>Sensores</Text>
          <Text style={styles.subtitle}>Temperatura e umidade das áreas</Text>
        </View>

        <TouchableOpacity style={styles.refreshButton} onPress={atualizarManual}>
          <Ionicons name="refresh" size={22} color="#fff" />
        </TouchableOpacity>
      </View>

      {/* RESUMO */}

      <View style={styles.cardsContainer}>
        <View style={styles.smallCard}>
          <Ionicons name="hardware-chip-outline" size={24} color="#fff" />
          <Text style={styles.cardNumber}>{sensores.length}</Text>
          <Text style={styles.cardLabel}>Sensores</Text>
        </View>

        <View style={[styles.smallCard, foraDaFaixa > 0 && styles.smallCardAlert]}>
          <Ionicons name="warning-outline" size={24} color="#fff" />
          <Text style={styles.cardNumber}>{foraDaFaixa}</Text>
          <Text style={styles.cardLabel}>Fora da faixa</Text>
        </View>
      </View>

      {mensagem ? <Text style={styles.errorText}>{mensagem}</Text> : null}

      {carregando ? (
        <ActivityIndicator size="large" color="#148577" style={{ marginTop: 40 }} />
      ) : null}

      {!carregando && !sensores.length && !mensagem ? (
        <Text style={styles.emptyText}>Nenhum sensor cadastrado.</Text>
      ) : null}

      {/* LISTA DE SENSORES */}

      {sensores.map((sensor) => {
        const ultima = sensor.ultima_leitura;
        const aberto = expandidoId === sensor.id_sensor;

        return (
          <TouchableOpacity
            key={sensor.id_sensor}
            style={[styles.sensorCard, { borderLeftColor: corDaSituacao(sensor.situacao) }]}
            onPress={() => alternarSensor(sensor.id_sensor)}
            activeOpacity={0.8}
          >
            <View style={styles.sensorHeader}>
              <View style={{ flex: 1 }}>
                <Text style={styles.sensorName}>{sensor.nome}</Text>
                <Text style={styles.sensorArea}>{sensor.area}</Text>
              </View>

              <View style={[styles.badge, { backgroundColor: corDaSituacao(sensor.situacao) }]}>
                <Text style={styles.badgeText}>{sensor.situacao}</Text>
              </View>
            </View>

            <View style={styles.valuesRow}>
              <View style={styles.valueBox}>
                <Ionicons name="thermometer-outline" size={22} color="#148577" />
                <Text style={styles.valueText}>
                  {formatarValor(ultima ? ultima.temperatura : null, 1)} °C
                </Text>
              </View>

              <View style={styles.valueBox}>
                <Ionicons name="water-outline" size={22} color="#148577" />
                <Text style={styles.valueText}>
                  {formatarValor(ultima ? ultima.umidade : null, 0)} %
                </Text>
              </View>
            </View>

            {sensor.motivos && sensor.motivos.length ? (
              <Text style={styles.reasonText}>{sensor.motivos.join('\n')}</Text>
            ) : null}

            <View style={styles.footerRow}>
              <Text style={styles.footerText}>
                Última leitura: {formatarDataHora(ultima ? ultima.timestamp : null)}
              </Text>

              {sensor.problemas_abertos ? (
                <Text style={styles.problemText}>
                  {sensor.problemas_abertos} problema(s) aberto(s)
                </Text>
              ) : null}
            </View>

            {/* ÚLTIMAS LEITURAS */}

            {aberto ? (
              <View style={styles.readingsBox}>
                <Text style={styles.readingsTitle}>Últimas leituras</Text>

                {carregandoLeituras ? <ActivityIndicator color="#148577" /> : null}

                {!carregandoLeituras && !leituras.length ? (
                  <Text style={styles.footerText}>Nenhuma leitura recebida.</Text>
                ) : null}

                {leituras.map((leitura) => (
                  <View key={leitura.id_leitura} style={styles.readingRow}>
                    <Text style={styles.readingDate}>{formatarDataHora(leitura.timestamp)}</Text>
                    <Text style={styles.readingValue}>
                      {formatarValor(leitura.temperatura, 1)} °C | {formatarValor(leitura.umidade, 0)} %
                    </Text>
                    <View style={[styles.dot, { backgroundColor: corDaSituacao(leitura.situacao) }]} />
                  </View>
                ))}
              </View>
            ) : null}
          </TouchableOpacity>
        );
      })}

      <View style={{ height: 40 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
    paddingHorizontal: 20,
  },

  header: {
    marginTop: 30,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },

  title: {
    color: '#148577',
    fontSize: 28,
    fontWeight: 'bold',
  },

  subtitle: {
    color: '#64748B',
    fontSize: 14,
    marginTop: 3,
  },

  refreshButton: {
    width: 46,
    height: 46,
    backgroundColor: '#148577',
    borderRadius: 5,
    justifyContent: 'center',
    alignItems: 'center',
  },

  cardsContainer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 20,
    marginBottom: 10,
  },

  smallCard: {
    backgroundColor: '#148577',
    width: '48%',
    borderRadius: 15,
    padding: 16,
  },

  smallCardAlert: {
    backgroundColor: '#DC2626',
  },

  cardNumber: {
    color: '#fff',
    fontSize: 26,
    fontWeight: 'bold',
    marginTop: 8,
  },

  cardLabel: {
    color: '#DBEAFE',
    marginTop: 2,
  },

  errorText: {
    color: '#DC2626',
    marginTop: 10,
    textAlign: 'center',
  },

  emptyText: {
    color: '#64748B',
    marginTop: 30,
    textAlign: 'center',
  },

  sensorCard: {
    backgroundColor: '#F8FAFC',
    borderRadius: 15,
    borderLeftWidth: 6,
    padding: 16,
    marginTop: 15,
    elevation: 2,
  },

  sensorHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },

  sensorName: {
    color: '#053d38',
    fontSize: 18,
    fontWeight: 'bold',
  },

  sensorArea: {
    color: '#64748B',
    marginTop: 2,
  },

  badge: {
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },

  badgeText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: 'bold',
  },

  valuesRow: {
    flexDirection: 'row',
    gap: 25,
    marginTop: 14,
  },

  valueBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },

  valueText: {
    color: '#053d38',
    fontSize: 24,
    fontWeight: 'bold',
  },

  reasonText: {
    color: '#DC2626',
    marginTop: 10,
    fontSize: 13,
  },

  footerRow: {
    marginTop: 12,
  },

  footerText: {
    color: '#64748B',
    fontSize: 13,
  },

  problemText: {
    color: '#DC2626',
    fontSize: 13,
    fontWeight: '600',
    marginTop: 3,
  },

  readingsBox: {
    marginTop: 14,
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0',
  },

  readingsTitle: {
    color: '#148577',
    fontWeight: 'bold',
    marginBottom: 8,
  },

  readingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 6,
  },

  readingDate: {
    color: '#64748B',
    fontSize: 13,
  },

  readingValue: {
    color: '#053d38',
    fontSize: 14,
    fontWeight: '600',
  },

  dot: {
    width: 10,
    height: 10,
    borderRadius: 5,
  },
});
