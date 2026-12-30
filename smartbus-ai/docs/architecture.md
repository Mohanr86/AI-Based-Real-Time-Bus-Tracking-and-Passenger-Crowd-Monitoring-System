# SmartBus AI diagrams

## System architecture

```mermaid
flowchart LR
 Web[React and Leaflet] --> N[Nginx]
 Mobile[Expo passenger and driver] --> N
 N --> API[FastAPI]
 API --> DB[(PostgreSQL and PostGIS)]
 API --> V[(Valkey limits)]
 API --> ML[Model registry and local artifacts]
 GPS[ESP32] --> M[TLS broker] --> Bridge --> API
 Camera[Door camera] --> Edge[Local inference] --> API
 GTFS[Authorized provider] --> Adapter --> API
```

## Data flow

```mermaid
flowchart TD
 Frame --> YOLOX --> ByteTrack --> Crossing --> Aggregate
 Aggregate --> Validate
 Fix --> Validate
 Validate --> Trip --> History
 History --> Features --> Train --> Evaluate --> Review --> Predict
 History --> Snapshot
 Predict --> Snapshot --> WebSocket
 Snapshot --> Rank --> Passenger
```

## Entity relationships

```mermaid
erDiagram
 USERS ||--o{ BUSES : drives
 USERS ||--o{ FAVORITES : saves
 BUSES ||--o{ FAVORITES : appears
 ROUTES ||--o{ BUSES : serves
 ROUTES ||--|{ ROUTE_STOPS : orders
 STOPS ||--o{ ROUTE_STOPS : joins
 BUSES ||--o{ DEVICES : authorizes
 BUSES ||--o{ ALERTS : triggers
 BUSES ||--o{ TRIPS : runs
 TRIPS ||--o{ GPS_LOCATIONS : records
 TRIPS ||--o{ PASSENGER_COUNTS : measures
 TRIPS ||--o{ STOP_EVENTS : reaches
 TRIPS ||--o{ PREDICTIONS : estimates
 STOPS ||--o{ PREDICTIONS : targets
```

## Use cases

```mermaid
flowchart LR
 Passenger --> Explore
 Passenger --> Recommendations
 Passenger --> Favorites
 Driver --> Start
 Driver --> ShareGPS
 Driver --> Calibrate
 Driver --> End
 Admin --> Assign
 Admin --> Provision
 Admin --> Reports
 Admin --> ModelReview
```

## Trip sequence

```mermaid
sequenceDiagram
 Driver->>API: Start assigned trip
 Driver->>API: Calibrate initial count
 Sensor->>API: Timestamped fix or count delta
 API->>DB: Lock trip and append observation
 DB-->>API: Committed
 API-->>Passenger: WebSocket fleet snapshot
 Passenger->>API: Location and destination
 API-->>Passenger: Ranked reachable services
 Driver->>API: End trip
 API-->>Passenger: Off duty
```

## Training sequence

```mermaid
sequenceDiagram
 Admin->>API: Request training
 API->>DB: Read completed trips
 API->>Trainer: Chronological partitions
 Trainer-->>API: Insufficient data or evaluated candidate
 API-->>Admin: Status and metrics
 Admin->>API: Activate reviewed version
 API->>DB: Switch active version
```
