# Modelo de datos operativo

La primera version implementada mantiene territorio, lecturas, incidencias y resultados en tablas independientes. Las variables exactas utilizadas por cada pronostico se conservan como una instantanea JSON para auditoria.

```mermaid
erDiagram
    ZONE ||--o{ TELEMETRY_READING : registra
    ZONE ||--o{ DAILY_INCIDENT_AGGREGATE : concentra
    ZONE ||--o{ DEMAND_FORECAST : pronostica

    ZONE {
        bigint id PK
        string code UK
        string name UK
        string settlement_type
        string postal_code
        smallint service_priority
        url official_reference
        boolean is_active
    }
    TELEMETRY_READING {
        bigint id PK
        bigint zone_id FK
        date observed_on
        decimal consumption_m3
        decimal tank_level_pct
        decimal supply_hours
        string source
        decimal quality_score
    }
    DAILY_INCIDENT_AGGREGATE {
        bigint id PK
        bigint zone_id FK
        date reported_on
        int leak_reports
        int no_water_reports
        string source
    }
    DEMAND_FORECAST {
        bigint id PK
        bigint zone_id FK
        date target_date
        decimal predicted_demand_m3
        decimal lower_bound_m3
        decimal upper_bound_m3
        string demand_pressure
        string model_version
        json feature_snapshot
        json provenance
        datetime created_at
    }
```

Restricciones importantes:

- una lectura de telemetria por zona y dia;
- un agregado de incidencias por zona y dia;
- catalogo territorial versionable y desactivable sin borrar historicos;
- indices compuestos para consultar rapidamente el historial por zona y fecha;
- `source` y `provenance` distinguen sensores, importaciones, datos simulados y clima externo.

Las migraciones ejecutables viven dentro de cada aplicacion Django, no en la carpeta de interfaz.
