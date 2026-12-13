ALTER TABLE cuentas
    ADD COLUMN fecha_nacimiento DATE NULL AFTER estado,
    ADD COLUMN especialidad VARCHAR(100) NULL AFTER fecha_nacimiento,
    ADD COLUMN tarifa_consulta DECIMAL(10, 2) NOT NULL DEFAULT 50.00 AFTER especialidad,
    ADD COLUMN tarjeta_profesional_archivo VARCHAR(120) NULL AFTER tarifa_consulta,
    ADD COLUMN tarjeta_profesional_mime VARCHAR(50) NULL AFTER tarjeta_profesional_archivo,
    ADD COLUMN saldo_creditos DECIMAL(12, 2) NOT NULL DEFAULT 0.00 AFTER tarjeta_profesional_mime,
    ADD COLUMN codigo_referido VARCHAR(24) NULL AFTER saldo_creditos,
    ADD COLUMN referido_por_id BIGINT UNSIGNED NULL AFTER codigo_referido,
    ADD COLUMN puntos_referido INT UNSIGNED NOT NULL DEFAULT 0 AFTER referido_por_id,
    ADD COLUMN premium_hasta DATE NULL AFTER puntos_referido,
    ADD COLUMN motivo_rechazo VARCHAR(255) NULL AFTER premium_hasta,
    ADD CONSTRAINT uq_cuentas_codigo_referido UNIQUE (codigo_referido),
    ADD CONSTRAINT fk_cuentas_referido_por FOREIGN KEY (referido_por_id) REFERENCES cuentas (id) ON DELETE SET NULL,
    ADD CONSTRAINT chk_cuentas_saldo_no_negativo CHECK (saldo_creditos >= 0),
    ADD CONSTRAINT chk_cuentas_tarifa_no_negativa CHECK (tarifa_consulta >= 0);

CREATE TABLE IF NOT EXISTS referidos_recompensados (
    id               BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    referidor_id     BIGINT UNSIGNED NOT NULL,
    referido_id      BIGINT UNSIGNED NOT NULL,
    puntos_otorgados INT UNSIGNED    NOT NULL,
    creado_en        TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_referidos_referido UNIQUE (referido_id),
    CONSTRAINT fk_ref_referidor FOREIGN KEY (referidor_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT fk_ref_referido FOREIGN KEY (referido_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    INDEX ix_ref_referidor (referidor_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS canjes_referidos (
    id                       BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    usuario_id               BIGINT UNSIGNED NOT NULL,
    puntos_usados            INT UNSIGNED    NOT NULL,
    meses_agregados          INT UNSIGNED    NOT NULL,
    premium_hasta_resultante DATE            NOT NULL,
    creado_en                TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_canjes_usuario FOREIGN KEY (usuario_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    INDEX ix_canjes_usuario (usuario_id, creado_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS dispositivos_wearable (
    id                    BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    paciente_id           BIGINT UNSIGNED NOT NULL,
    nombre_dispositivo    VARCHAR(100)    NOT NULL,
    fabricante            VARCHAR(80)     NOT NULL,
    identificador_externo VARCHAR(100)    NOT NULL,
    activo                TINYINT(1)      NOT NULL DEFAULT 1,
    ultima_sincronizacion TIMESTAMP       NULL,
    creado_en             TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dispositivo_paciente_ext UNIQUE (paciente_id, identificador_externo),
    CONSTRAINT fk_dispositivos_paciente FOREIGN KEY (paciente_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    INDEX ix_dispositivos_paciente (paciente_id, activo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS metricas_wearable (
    id             BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    paciente_id    BIGINT UNSIGNED NOT NULL,
    dispositivo_id BIGINT UNSIGNED NULL,
    esquema        ENUM('heart-rate', 'step-count', 'oxygen-saturation', 'sleep-duration') NOT NULL,
    valor          DECIMAL(10, 2)  NOT NULL,
    unidad         VARCHAR(30)     NOT NULL,
    medido_en      DATETIME        NOT NULL,
    external_id    VARCHAR(64)     NOT NULL,
    importado_en   TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_metricas_paciente_external UNIQUE (paciente_id, external_id),
    CONSTRAINT fk_metricas_paciente FOREIGN KEY (paciente_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT fk_metricas_dispositivo FOREIGN KEY (dispositivo_id) REFERENCES dispositivos_wearable (id) ON DELETE SET NULL,
    INDEX ix_metricas_pac_esq_fecha (paciente_id, esquema, medido_en DESC, id DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS consultas (
    id                      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    paciente_id             BIGINT UNSIGNED NOT NULL,
    profesional_id          BIGINT UNSIGNED NOT NULL,
    fecha_hora              DATETIME        NOT NULL,
    motivo                  VARCHAR(300)    NOT NULL,
    estado                  ENUM('agendada', 'en_curso', 'completada', 'cancelada') NOT NULL DEFAULT 'agendada',
    costo_creditos          DECIMAL(10, 2)  NOT NULL,
    consentimiento_wearable TINYINT(1)      NOT NULL DEFAULT 0,
    diagnostico_resumido    VARCHAR(300)    NULL,
    notas_clinicas          TEXT            NULL,
    creado_en               TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_consultas_paciente FOREIGN KEY (paciente_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT fk_consultas_profesional FOREIGN KEY (profesional_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT chk_consultas_costo_no_negativo CHECK (costo_creditos >= 0),
    INDEX ix_consultas_paciente (paciente_id, fecha_hora DESC),
    INDEX ix_consultas_profesional (profesional_id, fecha_hora DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS alertas_configuradas (
    id                          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    paciente_id                 BIGINT UNSIGNED NOT NULL,
    esquema                     ENUM('heart-rate', 'step-count', 'oxygen-saturation', 'sleep-duration') NOT NULL,
    operador                    ENUM('mayor_que', 'menor_que') NOT NULL,
    umbral                      DECIMAL(10, 2)  NOT NULL,
    activa                      TINYINT(1)      NOT NULL DEFAULT 1,
    notificar_profesional       TINYINT(1)      NOT NULL DEFAULT 0,
    profesional_id              BIGINT UNSIGNED NULL,
    ultima_metrica_disparada_id BIGINT UNSIGNED NULL,
    creado_en                   TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en              TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_alertas_paciente FOREIGN KEY (paciente_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT fk_alertas_profesional FOREIGN KEY (profesional_id) REFERENCES cuentas (id) ON DELETE SET NULL,
    INDEX ix_alertas_activas (activa, paciente_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS alertas_disparadas (
    id                     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    alerta_id              BIGINT UNSIGNED NOT NULL,
    paciente_id            BIGINT UNSIGNED NOT NULL,
    metrica_id             BIGINT UNSIGNED NOT NULL,
    esquema                ENUM('heart-rate', 'step-count', 'oxygen-saturation', 'sleep-duration') NOT NULL,
    valor_registrado       DECIMAL(10, 2)  NOT NULL,
    unidad                 VARCHAR(30)     NOT NULL,
    operador               ENUM('mayor_que', 'menor_que') NOT NULL,
    umbral                 DECIMAL(10, 2)  NOT NULL,
    notificado_paciente    TINYINT(1)      NOT NULL DEFAULT 1,
    notificado_profesional TINYINT(1)      NOT NULL DEFAULT 0,
    profesional_id         BIGINT UNSIGNED NULL,
    disparada_en           TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_alerta_metrica UNIQUE (alerta_id, metrica_id),
    CONSTRAINT fk_ad_alerta FOREIGN KEY (alerta_id) REFERENCES alertas_configuradas (id) ON DELETE CASCADE,
    CONSTRAINT fk_ad_paciente FOREIGN KEY (paciente_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    CONSTRAINT fk_ad_metrica FOREIGN KEY (metrica_id) REFERENCES metricas_wearable (id) ON DELETE CASCADE,
    CONSTRAINT fk_ad_profesional FOREIGN KEY (profesional_id) REFERENCES cuentas (id) ON DELETE SET NULL,
    INDEX ix_ad_paciente (paciente_id, disparada_en DESC),
    INDEX ix_ad_profesional (profesional_id, disparada_en DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS transferencias_credito (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    origen_id     BIGINT UNSIGNED NULL,
    destino_id    BIGINT UNSIGNED NOT NULL,
    monto         DECIMAL(12, 2)  NOT NULL,
    tipo          ENUM('transferencia', 'consulta', 'reembolso', 'inicial') NOT NULL DEFAULT 'transferencia',
    referencia_id BIGINT UNSIGNED NULL,
    concepto      VARCHAR(200)    NOT NULL DEFAULT '',
    creado_en     TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_trans_monto_positivo CHECK (monto > 0),
    CONSTRAINT fk_trans_origen FOREIGN KEY (origen_id) REFERENCES cuentas (id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_destino FOREIGN KEY (destino_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    INDEX ix_trans_origen (origen_id, creado_en DESC),
    INDEX ix_trans_destino (destino_id, creado_en DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS sesiones_revocadas (
    sid         VARCHAR(64)     PRIMARY KEY,
    cuenta_id   BIGINT UNSIGNED NOT NULL,
    expira_en   DATETIME        NOT NULL,
    revocada_en TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sr_cuenta FOREIGN KEY (cuenta_id) REFERENCES cuentas (id) ON DELETE CASCADE,
    INDEX ix_sr_expira (expira_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS rate_limit_intentos (
    id        BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    clave     VARCHAR(255) NOT NULL,
    creado_en DOUBLE       NOT NULL,
    expira_en DOUBLE       NOT NULL,
    INDEX ix_rl_clave_expira (clave, expira_en),
    INDEX ix_rl_expira (expira_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
