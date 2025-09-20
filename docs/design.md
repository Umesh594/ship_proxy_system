# Design Document - Ship Proxy System

## Sequence (Mermaid)
```mermaid
sequenceDiagram
    participant Browser
    participant ShipProxy as Ship Proxy (Client)
    participant Offshore as Offshore Proxy (Server)
    participant Internet as Internet Server

    Browser->>ShipProxy: HTTP Request (GET, POST, CONNECT)
    ShipProxy->>Offshore: framed TYPE_REQUEST (length + type + payload)
    Offshore->>Internet: forward request
    Internet-->>Offshore: response
    Offshore-->>ShipProxy: framed TYPE_RESPONSE
    ShipProxy-->>Browser: response
