# Modelo de datos por microservicio

Cada microservicio es dueño de sus tablas. Las referencias entre servicios
(usuario de un pronóstico, región de un trabajador) se guardan como
**identificador + copia del nombre**, nunca como llave foránea entre bases.

## h2o_usuarios · ms-usuarios

```mermaid
erDiagram
    AUTH_USER ||--o| OPERATOR_PROFILE : tiene
    AUTH_USER ||--o{ ACTIVITY_LOG : registra
    AUTH_USER ||--o{ OPERATOR_PROFILE : "crea (jefe)"

    AUTH_USER {
        bigint id PK
        string username UK "correo institucional"
        string password "hash PBKDF2"
        string first_name
        string last_name
        boolean is_staff "true = jefe"
        boolean is_active "false = bloqueado"
        datetime last_login
    }
    OPERATOR_PROFILE {
        bigint id PK
        bigint user_id FK
        string paternal_surname
        string maternal_surname
        string zone_code "referencia a ms-zonas"
        string zone_name "copia del nombre"
        bigint created_by_id FK
    }
    ACTIVITY_LOG {
        bigint id PK
        bigint user_id FK
        string action
        string module
        string description
        boolean successful
        json metadata
        inet ip_address
        string source_service "quién lo registró"
        datetime created_at
    }
```

## h2o_zonas · ms-zonas

```mermaid
erDiagram
    ZONE ||--o{ TELEMETRY_READING : registra
    ZONE ||--o{ DAILY_INCIDENT_AGGREGATE : concentra

    ZONE {
        bigint id PK
        string code UK "JIQ-CEN"
        string name UK "Centro"
        string settlement_type
        string postal_code
        smallint service_priority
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
    }
    DAILY_INCIDENT_AGGREGATE {
        bigint id PK
        bigint zone_id FK
        date reported_on
        int leak_reports
        int no_water_reports
        string source
    }
```

## h2o_pronosticos · ms-pronosticos

```mermaid
erDiagram
    DEMAND_FORECAST {
        bigint id PK "folio"
        bigint created_by_id "id en ms-usuarios"
        string created_by_name "copia"
        string created_by_role
        string zone_code "clave en ms-zonas"
        string zone_name "copia"
        date target_date
        decimal predicted_demand_m3
        decimal lower_bound_m3
        decimal upper_bound_m3
        string demand_pressure
        string capture_mode "automatico / manual"
        string model_version
        json feature_snapshot "variables usadas"
        json provenance "origen de cada variable"
        datetime created_at
    }
```
