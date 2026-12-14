# Despliegue — OrdenaPyme

Guía de despliegue en producción (plan.md §14 y §15). Producción usa **EC2 + RDS PostgreSQL 16 + S3**; el runtime no necesita Node.

## Infraestructura

| Componente | Detalle |
|---|---|
| Servidor | EC2 t3.micro, Ubuntu 24.04; security group solo 22/80/443 |
| Base de datos | RDS PostgreSQL 16 `db.t4g.micro`, acceso solo desde la EC2 |
| Archivos | Bucket S3 privado (media con URLs firmadas); estáticos vía WhiteNoise + nginx |
| Node.js | Solo para compilar CSS durante el despliegue; no queda como servicio |

## Pasos en la EC2

### 1. Preparación del servidor

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-pip nginx git

# Swap de 2 GB y swappiness bajo (t3.micro tiene poca RAM).
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
sudo sysctl vm.swappiness=10
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf

# Node 20 LTS (solo para compilar CSS).
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

### 2. Código y entorno

```bash
git clone <repo> /home/ubuntu/ordenapyme   # o git pull si ya está clonado
cd /home/ubuntu/ordenapyme
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Copiar la plantilla y completar con valores reales de producción.
cp .env.example .env
chmod 600 .env    # el .env lleva SECRET_KEY y credenciales; permisos 600 obligatorio
nano .env         # SECRET_KEY, ALLOWED_HOSTS, DATABASE_URL (RDS), AWS_*
```

### 3. CSS, base de datos y estáticos

```bash
npm ci && npm run build:css   # el CSS se compila aquí; no se versiona
python manage.py migrate
python manage.py collectstatic --noinput
```

### 4. Gunicorn con systemd

```bash
sudo cp deploy/ordenapyme.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ordenapyme
systemctl status ordenapyme   # debe estar active (running)
```

> El servicio escucha solo en `127.0.0.1:8000`; nunca se expone directo a Internet.

### 5. Nginx como proxy inverso

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/ordenapyme
sudo ln -s /etc/nginx/sites-available/ordenapyme /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo mkdir -p /var/www/certbot
sudo nginx -t && sudo systemctl reload nginx
```

### 6. HTTPS con certbot

```bash
sudo apt install -y snapd
sudo snap install --classic certbot
sudo ln -s /snap/bin/certbot /usr/bin/certbot
sudo certbot --nginx -d ordenapyme.cl -d www.ordenapyme.cl
# Renovación automática:
sudo certbot renew --dry-run
```

### 7. Verificación final

- `/admin` responde por HTTPS y redirige desde HTTP.
- `DEBUG=False` en producción (lo fija `config/settings/prod.py`).
- `python manage.py check --deploy` sin advertencias críticas.

## Respaldos (§15)

- `pg_dump` diario del RDS a un bucket S3, retención 7 días.
- Snapshot automático de RDS activado (retención 7 días).
- **Probar la restauración** antes del piloto; un respaldo sin probar no es un respaldo.

## Checklist previo al piloto

- [ ] HTTPS activo y redirección desde HTTP.
- [ ] `DEBUG=False` y `SECRET_KEY` fuera del repositorio.
- [ ] Usuario de base sin privilegios de superusuario.
- [ ] Respaldo configurado y **restauración probada**.
- [ ] `cargar_demo` o catálogo real cargado.
- [ ] Los 5 flujos críticos recorridos a mano (alta producto, entrada, venta, anulación, alerta).

## Actualizaciones posteriores

```bash
cd /home/ubuntu/ordenapyme && git pull \
  && source .venv/bin/activate && pip install -r requirements.txt \
  && npm ci && npm run build:css \
  && python manage.py migrate \
  && python manage.py collectstatic --noinput \
  && sudo systemctl restart ordenapyme
```