# HealthSync

Plataforma web de salud digital con sincronización de wearables, consultas médicas virtuales, alertas de salud programadas y transferencias de crédito.

- Ficha de entrega y cuentas de prueba: [`ENTREGA.md`](ENTREGA.md)
- Guía para el grupo auditor: [`GUIA_AUDITOR.md`](GUIA_AUDITOR.md)

## Arranque rápido

```bash
cp .env.example .env
docker compose up --build
```

En Windows PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Accesos locales:

- Aplicación web: [http://localhost:8081](http://localhost:8081)
- Bandeja de correos (Mailpit): [http://localhost:8025](http://localhost:8025)

## Comandos útiles

| Acción | Comando |
|---|---|
| Ver logs de un servicio | `docker compose logs -f backend` |
| Reiniciar desde cero | `docker compose down -v && docker compose up --build` |
| Consola MySQL | `docker compose exec db mysql -u root -p app` |
