-- KEEP STOCK - ESTRUTURA DO BANCO DE DADOS
-- Compatibilidade: MariaDB / MySQL (execucao pelo MySQL Workbench)
--
-- Este arquivo cria a estrutura final do banco.
-- Nao apaga o banco nem remove tabelas ou registros existentes.
-- ATENCAO: CREATE TABLE IF NOT EXISTS nao altera tabelas antigas que ja
-- existam. Para atualizar um banco em uso, e necessario um script de
-- migracao especifico para a estrutura atual.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `keep_stock`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `keep_stock`;

-- =====================================================================
-- 1. CADASTROS BASICOS
-- =====================================================================

CREATE TABLE IF NOT EXISTS `fornecedores` (
  `id_fornecedor` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(150) NULL,
  `cnpj` VARCHAR(14) NULL,
  `telefone` VARCHAR(20) NULL,
  `email` VARCHAR(150) NULL,
  `endereco` VARCHAR(255) NULL,
  `prod_fornecido` VARCHAR(255) NULL,
  `imagem_url` LONGTEXT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_fornecedor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `clientes` (
  `id_cliente` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(150) NULL,
  `cpf_cnpj` VARCHAR(14) NULL,
  `telefone` VARCHAR(20) NULL,
  `email` VARCHAR(150) NULL,
  `endereco` VARCHAR(255) NULL,
  `imagem_url` LONGTEXT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_cliente`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `usuarios` (
  `id_usuario` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(120) NULL,
  `email` VARCHAR(150) NOT NULL,
  `senha` VARCHAR(255) NULL COMMENT 'Armazenar somente hash da senha',
  `cpf` VARCHAR(11) NOT NULL,
  `telefone` VARCHAR(20) NULL,
  `ativo` TINYINT(1) NOT NULL DEFAULT 1,
  `criado_em` DATE NULL,
  `imagem_url` LONGTEXT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_usuario`),
  UNIQUE KEY `usuarios_email_key` (`email`),
  UNIQUE KEY `usuarios_cpf_key` (`cpf`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 2. PRODUTOS E LOTES
-- A chave estrangeira de produtos para areas_estoque e adicionada no fim
-- para resolver a dependencia circular entre produtos, lotes e areas.
-- =====================================================================

CREATE TABLE IF NOT EXISTS `produtos` (
  `id_produto` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(150) NOT NULL,
  `categoria` VARCHAR(80) NULL,
  `unidade_medida` VARCHAR(80) NULL,
  `descricao` TEXT NULL,
  `fabricante` VARCHAR(150) NULL,
  `valor_unitario_venda` DECIMAL(10,2) NULL,
  `valor_unitario_custo` DECIMAL(10,2) NULL,
  `quantidade_produto` INT NULL DEFAULT 0,
  `quantidade_minima` INT NULL DEFAULT 0,
  `controlado` VARCHAR(3) NULL,
  `id_area` INT NULL,
  `prateleira` INT NULL,
  `andar` INT NULL,
  `imagem_url` LONGTEXT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_produto`),
  KEY `produtos_id_area_idx` (`id_area`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `lotes` (
  `id_lote` INT NOT NULL AUTO_INCREMENT,
  `id_produto` INT NULL,
  `id_fornecedor` INT NULL,
  `data_fabricacao` DATE NULL,
  `data_validade` DATE NULL,
  `quantidade_lote` INT NOT NULL,
  `quantidade_minima` INT NOT NULL,
  `codigo` VARCHAR(250) NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_lote`),
  KEY `lotes_id_produto_idx` (`id_produto`),
  KEY `lotes_id_fornecedor_idx` (`id_fornecedor`),
  CONSTRAINT `lotes_id_produto_fkey`
    FOREIGN KEY (`id_produto`) REFERENCES `produtos` (`id_produto`),
  CONSTRAINT `lotes_id_fornecedor_fkey`
    FOREIGN KEY (`id_fornecedor`) REFERENCES `fornecedores` (`id_fornecedor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `areas_estoque` (
  `id_area` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(255) NULL,
  `rua_prat` VARCHAR(14) NULL COMMENT 'Identificacao da rua, por exemplo de A a Z',
  `area_prat` INT NULL,
  `area_rua` VARCHAR(255) NULL,
  `area_codigo` VARCHAR(255) NULL,
  `nivel_prat` INT NULL COMMENT 'Nivel vertical',
  `distancia_entre_prat` VARCHAR(255) NULL COMMENT 'Distancia horizontal',
  `descricao` VARCHAR(255) NULL,
  `id_lote` INT NULL,
  `temperatura_max` INT NULL,
  `temperatura_min` INT NULL,
  `umidade_min` INT NULL,
  `umidade_max` INT NULL,
  `quantidade_prateleiras` INT NULL DEFAULT 4,
  `andares_prateleira` INT NULL DEFAULT 4,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_area`),
  KEY `areas_estoque_id_lote_idx` (`id_lote`),
  CONSTRAINT `areas_estoque_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 3. CAMARAS FRIAS E FUNCIONARIOS
-- =====================================================================

CREATE TABLE IF NOT EXISTS `camaras_frias` (
  `id_camara_fria` INT NOT NULL AUTO_INCREMENT,
  `nome` VARCHAR(80) NULL,
  `gavetas` VARCHAR(20) NULL,
  `refrigeradores_disponiveis` VARCHAR(50) NULL,
  `temperatura_atual` DECIMAL(10,2) NULL,
  `temperatura_min` DECIMAL(10,2) NULL,
  `temperatura_max` DECIMAL(10,2) NULL,
  `id_produto` INT NULL,
  PRIMARY KEY (`id_camara_fria`),
  KEY `camaras_frias_id_produto_idx` (`id_produto`),
  CONSTRAINT `camaras_frias_id_produto_fkey`
    FOREIGN KEY (`id_produto`) REFERENCES `produtos` (`id_produto`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `funcionarios` (
  `id_funcionario` INT NOT NULL AUTO_INCREMENT,
  `id_usuario` INT NULL,
  `cargo` VARCHAR(80) NULL,
  `setor` VARCHAR(50) NULL,
  `salario` DECIMAL(10,2) NULL,
  `imagem_url` LONGTEXT NULL,
  PRIMARY KEY (`id_funcionario`),
  KEY `funcionarios_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `funcionarios_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 4. ALERTAS, DESCARTES E DEVOLUCOES
-- =====================================================================

CREATE TABLE IF NOT EXISTS `alertas` (
  `id_alerta` INT NOT NULL AUTO_INCREMENT,
  `tipo_alerta` VARCHAR(100) NULL,
  `mensagem` VARCHAR(255) NULL,
  `nivel` VARCHAR(20) NULL COMMENT 'Exemplos: leve, grave, urgente',
  `data_criacao` DATE NULL,
  `id_camara` INT NULL,
  `id_produto` INT NULL,
  PRIMARY KEY (`id_alerta`),
  KEY `alertas_id_camara_idx` (`id_camara`),
  KEY `alertas_id_produto_idx` (`id_produto`),
  CONSTRAINT `alertas_id_camara_fkey`
    FOREIGN KEY (`id_camara`) REFERENCES `camaras_frias` (`id_camara_fria`),
  CONSTRAINT `alertas_id_produto_fkey`
    FOREIGN KEY (`id_produto`) REFERENCES `produtos` (`id_produto`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `descartes` (
  `id_descarte` INT NOT NULL AUTO_INCREMENT,
  `id_motivo` INT NOT NULL,
  `id_lote` INT NULL,
  `id_produto` INT NULL,
  `quantidade` INT NOT NULL,
  `data_descarte` DATE NULL,
  `observacao` VARCHAR(255) NULL,
  PRIMARY KEY (`id_descarte`),
  KEY `descartes_id_lote_idx` (`id_lote`),
  KEY `descartes_id_produto_idx` (`id_produto`),
  CONSTRAINT `descartes_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `descartes_id_produto_fkey`
    FOREIGN KEY (`id_produto`) REFERENCES `produtos` (`id_produto`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `devolucao` (
  `id_devolucao` INT NOT NULL AUTO_INCREMENT,
  `id_lote` INT NULL,
  `motivo` TEXT NOT NULL,
  PRIMARY KEY (`id_devolucao`),
  KEY `devolucao_id_lote_idx` (`id_lote`),
  CONSTRAINT `devolucao_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 5. ENTRADAS, INSPECOES E MOVIMENTACOES DE ESTOQUE
-- =====================================================================

CREATE TABLE IF NOT EXISTS `entrada_produtos` (
  `id_entrada` INT NOT NULL AUTO_INCREMENT,
  `id_lote` INT NOT NULL,
  `quantidade` INT NOT NULL,
  `data_entrada` DATE NULL,
  `id_usuario` INT NULL,
  PRIMARY KEY (`id_entrada`),
  KEY `entrada_produtos_id_lote_idx` (`id_lote`),
  KEY `entrada_produtos_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `entrada_produtos_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `entrada_produtos_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspecoes_estoque` (
  `id_inspecao_estoque` INT NOT NULL AUTO_INCREMENT,
  `id_lote` INT NOT NULL,
  `quantidade_contada` INT NOT NULL,
  `status_inspecoes_estoque` VARCHAR(50) NULL,
  `observacao` VARCHAR(255) NULL,
  `id_usuario` INT NOT NULL,
  `data_inspecao` DATE NULL,
  PRIMARY KEY (`id_inspecao_estoque`),
  KEY `inspecoes_estoque_id_lote_idx` (`id_lote`),
  KEY `inspecoes_estoque_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `inspecoes_estoque_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `inspecoes_estoque_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `movimentacoes_estoque` (
  `id_movimentacoes_estoque` INT NOT NULL AUTO_INCREMENT,
  `tipo_movimentacao` INT NULL COMMENT 'Tipo de entrada ou saida',
  `quantidade` INT NULL,
  `data_hora` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `id_lote` INT NULL,
  `id_usuario` INT NULL,
  PRIMARY KEY (`id_movimentacoes_estoque`),
  KEY `movimentacoes_estoque_id_lote_idx` (`id_lote`),
  KEY `movimentacoes_estoque_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `movimentacoes_estoque_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `movimentacoes_estoque_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 6. NOTIFICACOES E PEDIDOS
-- =====================================================================

CREATE TABLE IF NOT EXISTS `notificacoes` (
  `id_notificacao` INT NOT NULL AUTO_INCREMENT,
  `titulo` VARCHAR(90) NULL,
  `mensagem` VARCHAR(255) NULL,
  `data_envio` DATE NULL,
  `id_usuario` INT NULL,
  `tipo` VARCHAR(50) NULL,
  `link` VARCHAR(255) NULL,
  PRIMARY KEY (`id_notificacao`),
  KEY `notificacoes_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `notificacoes_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `pedidos` (
  `id_pedido` INT NOT NULL AUTO_INCREMENT,
  `data_pedido` DATE NULL,
  `status_pedido` VARCHAR(50) NULL,
  `data_prevista` DATE NULL,
  `id_cliente` INT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_pedido`),
  KEY `pedidos_id_cliente_idx` (`id_cliente`),
  CONSTRAINT `pedidos_id_cliente_fkey`
    FOREIGN KEY (`id_cliente`) REFERENCES `clientes` (`id_cliente`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `pedido_itens` (
  `id_item` INT NOT NULL AUTO_INCREMENT,
  `id_pedido` INT NULL,
  `id_lote` INT NULL,
  `id_produto` INT NULL,
  `quantidade` INT NOT NULL,
  `preco_unitario` DECIMAL(10,2) NULL,
  PRIMARY KEY (`id_item`),
  KEY `pedido_itens_id_pedido_idx` (`id_pedido`),
  KEY `pedido_itens_id_lote_idx` (`id_lote`),
  KEY `pedido_itens_id_produto_idx` (`id_produto`),
  CONSTRAINT `pedido_itens_id_pedido_fkey`
    FOREIGN KEY (`id_pedido`) REFERENCES `pedidos` (`id_pedido`),
  CONSTRAINT `pedido_itens_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `pedido_itens_id_produto_fkey`
    FOREIGN KEY (`id_produto`) REFERENCES `produtos` (`id_produto`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `permissoes` (
  `id_permissao` INT NOT NULL AUTO_INCREMENT,
  `recurso` VARCHAR(100) NULL,
  `acao` VARCHAR(100) NULL,
  PRIMARY KEY (`id_permissao`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `saidas_produtos` (
  `id_saida` INT NOT NULL AUTO_INCREMENT,
  `quantidade` INT NOT NULL,
  `data_saida` DATE NULL,
  `id_lote` INT NULL,
  `id_usuario` INT NULL,
  `id_cliente` INT NULL,
  `id_pedido` INT NULL,
  PRIMARY KEY (`id_saida`),
  KEY `saidas_produtos_id_lote_idx` (`id_lote`),
  KEY `saidas_produtos_id_usuario_idx` (`id_usuario`),
  KEY `saidas_produtos_id_cliente_idx` (`id_cliente`),
  KEY `saidas_produtos_id_pedido_idx` (`id_pedido`),
  CONSTRAINT `saidas_produtos_id_lote_fkey`
    FOREIGN KEY (`id_lote`) REFERENCES `lotes` (`id_lote`),
  CONSTRAINT `saidas_produtos_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`),
  CONSTRAINT `saidas_produtos_id_cliente_fkey`
    FOREIGN KEY (`id_cliente`) REFERENCES `clientes` (`id_cliente`),
  CONSTRAINT `saidas_produtos_id_pedido_fkey`
    FOREIGN KEY (`id_pedido`) REFERENCES `pedidos` (`id_pedido`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 7. SENSORES E LEITURAS
-- =====================================================================

CREATE TABLE IF NOT EXISTS `sensores` (
  `id_sensor` INT NOT NULL AUTO_INCREMENT,
  `tipo` VARCHAR(50) NULL,
  `id_camara` INT NULL,
  `id_area` INT NULL,
  `device_id` VARCHAR(255) NULL,
  `prateleira` INT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_sensor`),
  KEY `sensores_id_camara_idx` (`id_camara`),
  KEY `sensores_id_area_idx` (`id_area`),
  CONSTRAINT `sensores_id_camara_fkey`
    FOREIGN KEY (`id_camara`) REFERENCES `camaras_frias` (`id_camara_fria`),
  CONSTRAINT `sensores_id_area_fkey`
    FOREIGN KEY (`id_area`) REFERENCES `areas_estoque` (`id_area`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `temperaturas_controladas` (
  `id_registro` INT NOT NULL AUTO_INCREMENT,
  `valor` DECIMAL(6,2) NOT NULL,
  `data_hora` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `status_sensor` VARCHAR(30) NULL,
  `id_sensor` INT NULL,
  PRIMARY KEY (`id_registro`),
  KEY `temperaturas_controladas_id_sensor_idx` (`id_sensor`),
  CONSTRAINT `temperaturas_controladas_id_sensor_fkey`
    FOREIGN KEY (`id_sensor`) REFERENCES `sensores` (`id_sensor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `leituras` (
  `id_leitura` BIGINT NOT NULL AUTO_INCREMENT,
  `id_sensor` INT NULL,
  `device_id` VARCHAR(255) NULL,
  `timestamp` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `valor` DECIMAL(10,2) NULL,
  `status_sensor` VARCHAR(30) NULL,
  PRIMARY KEY (`id_leitura`),
  KEY `leituras_id_sensor_idx` (`id_sensor`, `timestamp`),
  KEY `leituras_device_id_idx` (`device_id`, `timestamp`),
  CONSTRAINT `leituras_id_sensor_fkey`
    FOREIGN KEY (`id_sensor`) REFERENCES `sensores` (`id_sensor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 8. OCORRENCIAS E PREFERENCIAS DO USUARIO
-- =====================================================================

CREATE TABLE IF NOT EXISTS `ocorrencias` (
  `id_ocorrencia` BIGINT NOT NULL AUTO_INCREMENT,
  `id_area` INT NULL,
  `id_sensor` INT NULL,
  `tipo` VARCHAR(50) NOT NULL,
  `titulo` VARCHAR(255) NOT NULL,
  `descricao` TEXT NULL,
  `status` VARCHAR(50) DEFAULT 'Aberta',
  `origem` VARCHAR(50) DEFAULT 'Manual',
  `id_usuario` INT NULL,
  `data_ocorrencia` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_ocorrencia`),
  KEY `ocorrencias_id_area_idx` (`id_area`),
  KEY `ocorrencias_id_sensor_idx` (`id_sensor`),
  KEY `ocorrencias_id_usuario_idx` (`id_usuario`),
  CONSTRAINT `ocorrencias_id_area_fkey`
    FOREIGN KEY (`id_area`) REFERENCES `areas_estoque` (`id_area`),
  CONSTRAINT `ocorrencias_id_sensor_fkey`
    FOREIGN KEY (`id_sensor`) REFERENCES `sensores` (`id_sensor`),
  CONSTRAINT `ocorrencias_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `preferencias_usuario` (
  `id_preferencia` BIGINT NOT NULL AUTO_INCREMENT,
  `id_usuario` INT NOT NULL,
  `notificar_estoque_baixo` BOOLEAN DEFAULT TRUE,
  `notificar_pedidos` BOOLEAN DEFAULT TRUE,
  `notificar_sensores` BOOLEAN DEFAULT TRUE,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_preferencia`),
  UNIQUE KEY `preferencias_usuario_id_usuario_key` (`id_usuario`),
  CONSTRAINT `preferencias_usuario_id_usuario_fkey`
    FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- 9. RELACOES E MIGRACAO DE COLUNAS
-- As colunas sao verificadas antes de serem adicionadas.
-- =====================================================================

-- =====================================================================
-- 10. ATUALIZACAO COMPATIVEL COM MYSQL / MARIADB
-- Adiciona somente colunas e indices que ainda nao existem.
-- Nao utiliza ALTER TABLE ... ADD ... IF NOT EXISTS.
-- =====================================================================

DROP PROCEDURE IF EXISTS `ks_add_column`;
DROP PROCEDURE IF EXISTS `ks_add_index`;
DROP PROCEDURE IF EXISTS `ks_add_fk`;

DELIMITER $$

CREATE PROCEDURE `ks_add_column`(
  IN p_tabela VARCHAR(64),
  IN p_coluna VARCHAR(64),
  IN p_definicao TEXT
)
BEGIN
  DECLARE v_existe INT DEFAULT 0;

  SELECT COUNT(*) INTO v_existe
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = p_tabela
    AND COLUMN_NAME = p_coluna;

  IF v_existe = 0 THEN
    SET @ks_sql = CONCAT(
      'ALTER TABLE `', p_tabela,
      '` ADD COLUMN `', p_coluna, '` ',
      p_definicao
    );
    PREPARE ks_stmt FROM @ks_sql;
    EXECUTE ks_stmt;
    DEALLOCATE PREPARE ks_stmt;
  END IF;
END$$

CREATE PROCEDURE `ks_add_index`(
  IN p_tabela VARCHAR(64),
  IN p_indice VARCHAR(64),
  IN p_colunas TEXT
)
BEGIN
  DECLARE v_existe INT DEFAULT 0;

  SELECT COUNT(*) INTO v_existe
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = p_tabela
    AND INDEX_NAME = p_indice;

  IF v_existe = 0 THEN
    SET @ks_sql = CONCAT(
      'ALTER TABLE `', p_tabela,
      '` ADD INDEX `', p_indice, '` ',
      p_colunas
    );
    PREPARE ks_stmt FROM @ks_sql;
    EXECUTE ks_stmt;
    DEALLOCATE PREPARE ks_stmt;
  END IF;
END$$

CREATE PROCEDURE `ks_add_fk`(
  IN p_tabela VARCHAR(64),
  IN p_constraint VARCHAR(64),
  IN p_coluna VARCHAR(64),
  IN p_tabela_referenciada VARCHAR(64),
  IN p_coluna_referenciada VARCHAR(64)
)
BEGIN
  DECLARE v_existe INT DEFAULT 0;

  SELECT COUNT(*) INTO v_existe
  FROM information_schema.KEY_COLUMN_USAGE
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = p_tabela
    AND COLUMN_NAME = p_coluna
    AND REFERENCED_TABLE_SCHEMA = DATABASE()
    AND REFERENCED_TABLE_NAME = p_tabela_referenciada
    AND REFERENCED_COLUMN_NAME = p_coluna_referenciada;

  IF v_existe = 0 THEN
    SET @ks_sql = CONCAT(
      'ALTER TABLE `', p_tabela,
      '` ADD CONSTRAINT `', p_constraint,
      '` FOREIGN KEY (`', p_coluna,
      '`) REFERENCES `', p_tabela_referenciada,
      '` (`', p_coluna_referenciada, '`)'
    );
    PREPARE ks_stmt FROM @ks_sql;
    EXECUTE ks_stmt;
    DEALLOCATE PREPARE ks_stmt;
  END IF;
END$$

DELIMITER ;

-- 10.1 Datas de criacao e atualizacao dos cadastros
CALL `ks_add_column`('areas_estoque', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('areas_estoque', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');
CALL `ks_add_column`('produtos', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('produtos', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');
CALL `ks_add_column`('fornecedores', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('fornecedores', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');
CALL `ks_add_column`('clientes', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('clientes', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');
CALL `ks_add_column`('pedidos', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('pedidos', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');

-- 10.2 Sensores
CALL `ks_add_column`('sensores', 'device_id', 'VARCHAR(255) NULL');
CALL `ks_add_column`('sensores', 'prateleira', 'INT NULL');
CALL `ks_add_column`('sensores', 'created_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP');
CALL `ks_add_column`('sensores', 'updated_at', 'TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');

-- 10.3 Leituras
CALL `ks_add_column`('leituras', 'id_sensor', 'INT NULL');
CALL `ks_add_column`('leituras', 'device_id', 'VARCHAR(255) NULL');
CALL `ks_add_index`('leituras', 'leituras_id_sensor_idx', '(`id_sensor`, `timestamp`)');
CALL `ks_add_index`('leituras', 'leituras_device_id_idx', '(`device_id`, `timestamp`)');

-- 10.4 Areas de estoque
CALL `ks_add_column`('areas_estoque', 'nome', 'VARCHAR(255) NULL');
CALL `ks_add_column`('areas_estoque', 'descricao', 'VARCHAR(255) NULL');
CALL `ks_add_column`('areas_estoque', 'rua_prat', 'VARCHAR(14) NULL');
CALL `ks_add_column`('areas_estoque', 'area_prat', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'area_rua', 'VARCHAR(255) NULL');
CALL `ks_add_column`('areas_estoque', 'area_codigo', 'VARCHAR(255) NULL');
CALL `ks_add_column`('areas_estoque', 'nivel_prat', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'distancia_entre_prat', 'VARCHAR(255) NULL');
CALL `ks_add_column`('areas_estoque', 'temperatura_max', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'temperatura_min', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'umidade_min', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'umidade_max', 'INT NULL');
CALL `ks_add_column`('areas_estoque', 'quantidade_prateleiras', 'INT NULL DEFAULT 4');
CALL `ks_add_column`('areas_estoque', 'andares_prateleira', 'INT NULL DEFAULT 4');

-- 10.5 Produtos
CALL `ks_add_column`('fornecedores', 'cep', 'VARCHAR(9) NULL');
CALL `ks_add_column`('produtos', 'id_area', 'INT NULL');
CALL `ks_add_column`('produtos', 'prateleira', 'INT NULL');
CALL `ks_add_column`('produtos', 'andar', 'INT NULL');
CALL `ks_add_column`('produtos', 'fornecedor', 'VARCHAR(255) NULL');
CALL `ks_add_column`('produtos', 'id_fornecedor', 'INT NULL');
CALL `ks_add_column`('produtos', 'quantidade_atual', 'INT NULL DEFAULT 0');

UPDATE `produtos`
SET `quantidade_atual` = COALESCE(`quantidade_produto`, 0)
WHERE `id_produto` > 0
  AND `quantidade_atual` IS NULL;

-- 10.6 Saidas vinculadas a pedidos
CALL `ks_add_column`('saidas_produtos', 'id_pedido', 'INT NULL');

-- 10.7 Notificacoes
CALL `ks_add_column`('notificacoes', 'tipo', 'VARCHAR(50) NULL');
CALL `ks_add_column`('notificacoes', 'link', 'VARCHAR(255) NULL');

-- 10.8 Relacoes entre tabelas
-- Verifica a relacao por coluna/tabela referenciada, nao apenas pelo nome.
CALL `ks_add_fk`('leituras', 'leituras_id_sensor_fkey', 'id_sensor', 'sensores', 'id_sensor');
CALL `ks_add_fk`('produtos', 'produtos_id_area_fkey', 'id_area', 'areas_estoque', 'id_area');
CALL `ks_add_fk`('produtos', 'fk_produtos_fornecedor', 'id_fornecedor', 'fornecedores', 'id_fornecedor');
CALL `ks_add_fk`('saidas_produtos', 'saidas_produtos_id_pedido_fkey', 'id_pedido', 'pedidos', 'id_pedido');

-- Remove as procedures auxiliares ao terminar.
DROP PROCEDURE IF EXISTS `ks_add_column`;
DROP PROCEDURE IF EXISTS `ks_add_index`;
DROP PROCEDURE IF EXISTS `ks_add_fk`;

-- =====================================================================
-- 11. CONFERENCIA
-- =====================================================================

SELECT `VERSION()` AS `versao_servidor`;
SELECT `DATABASE()` AS `banco_selecionado`;

SELECT
  'Estrutura Keep Stock criada/conferida e atualizacao aplicada.' AS `resultado`;

-- FIM DO SCRIPT
-- Nao adicionar DROP DATABASE aqui: esse comando apagaria o banco.