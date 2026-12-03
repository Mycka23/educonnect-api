-- EduConnect - criação do banco (executado automaticamente pelo container MySQL)
CREATE DATABASE IF NOT EXISTS educonnect CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE educonnect;

CREATE TABLE IF NOT EXISTS participantes (
    id         INT          NOT NULL AUTO_INCREMENT,
    nome       VARCHAR(150) NOT NULL,
    email      VARCHAR(150) NOT NULL,
    criado_em  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT uq_participantes_email UNIQUE (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS eventos (
    id           INT          NOT NULL AUTO_INCREMENT,
    titulo       VARCHAR(200) NOT NULL,
    descricao    TEXT         NULL,
    data_inicio  DATETIME     NOT NULL,
    data_fim     DATETIME     NOT NULL,
    capacidade   INT          NOT NULL,
    situacao     ENUM('PLANEJADO','ABERTO','ENCERRADO','CANCELADO') NOT NULL DEFAULT 'PLANEJADO',
    criado_em    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT ck_eventos_capacidade CHECK (capacidade > 0),
    CONSTRAINT ck_eventos_periodo    CHECK (data_fim >= data_inicio),
    INDEX idx_eventos_situacao (situacao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS inscricoes (
    id               INT      NOT NULL AUTO_INCREMENT,
    participante_id  INT      NOT NULL,
    evento_id        INT      NOT NULL,
    situacao         ENUM('CONFIRMADA','CANCELADA') NOT NULL DEFAULT 'CONFIRMADA',
    criada_em        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelada_em     DATETIME NULL,
    PRIMARY KEY (id),
    -- no máximo uma inscrição por participante/evento (reinscrição reativa a mesma linha)
    CONSTRAINT uq_inscricao_participante_evento UNIQUE (participante_id, evento_id),
    CONSTRAINT fk_inscricao_participante FOREIGN KEY (participante_id) REFERENCES participantes (id),
    CONSTRAINT fk_inscricao_evento       FOREIGN KEY (evento_id)       REFERENCES eventos (id),
    INDEX idx_inscricoes_evento_situacao (evento_id, situacao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
