# Financefy

Sistema web de controle financeiro pessoal desenvolvido como projeto de portfólio full stack.

O usuário pode cadastrar contas, registrar receitas e despesas, organizar categorias, acompanhar saldos e relatórios mensais e guardar comprovantes em PDF.

## Tecnologias

- **Frontend:** React, TypeScript, Vite, React Router e Recharts.
- **Backend:** Python, Django e Django REST Framework.
- **Autenticação:** JWT com access token em memória e refresh token em cookie HttpOnly.
- **Banco:** SQLite para desenvolvimento local ou PostgreSQL com Docker.
- **Infraestrutura:** Docker Compose, GitHub Actions, configuração de deploy para Render e Vercel.

## Executar localmente

Pré-requisitos: Python 3.12 e Node.js 22+.

```bash
git clone https://github.com/Jamersom-silva/Financefy.git
cd Financefy
python -m venv .venv
```

Ative o ambiente virtual: `.venv\Scripts\activate` no Windows ou `source .venv/bin/activate` no Linux/macOS.

```bash
pip install -r backend/requirements.txt
python backend/manage.py migrate
python backend/manage.py runserver
```

Em outro terminal:

```bash
cd frontend
npm ci
npm run dev
```

- Aplicação: http://localhost:5173
- API: http://127.0.0.1:8000/api/v1/
- Swagger: http://127.0.0.1:8000/api/docs/
- Administração: http://127.0.0.1:8000/admin/ (opcional; crie um superusuário com `python backend/manage.py createsuperuser`).

### Docker

Copie `.env.example` para `.env` (no PowerShell: `Copy-Item .env.example .env`; no Linux/macOS: `cp .env.example .env`). O arquivo contém valores exclusivos de desenvolvimento.

```bash
docker compose up --build
```

As migrações são executadas automaticamente após o banco estiver disponível.

## Testes

```bash
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py test
cd frontend
npm ci
npm run lint
npm run build
```

A suíte do backend inclui testes de autenticação, isolamento de dados, validação e atualização de saldos, relatórios e anexos.

## Deploy e configuração

- Backend: use `backend/render.yaml` como referência, com PostgreSQL, `DEBUG=False`, `SECRET_KEY` forte e exclusiva, `CLIENT_URL` com a origem real do frontend e `ALLOWED_HOSTS` caso use domínio próprio.
- Frontend: publique a pasta `frontend` com o preset Vite. Configure `VITE_API_BASE_URL` apontando para a API HTTPS, incluindo `/api/v1`. Em desenvolvimento, o proxy Vite usa a rota relativa `/api/v1`.
- Para evitar bloqueio de cookies de terceiros em ambientes separados, prefira frontend e API sob o mesmo site ou um proxy reverso sob a mesma origem.
- Os PDFs precisam de armazenamento persistente e privado. Configure um volume persistente ou backend de armazenamento privado antes de usar uma hospedagem com disco efêmero.
- Nunca envie arquivos `.env`, chaves ou dados financeiros reais ao GitHub. Utilize dados fictícios para demonstrações e substitua credenciais que já tenham sido expostas.

## Estrutura

```text
backend/       Django, API REST, modelos e testes
frontend/      React, componentes, páginas e integração com API
.github/       Integração contínua
docker-compose.yml
```

Este projeto é destinado a fins educacionais e de portfólio, não é um serviço financeiro certificado.

**Autor:** [Jamersom Silva](https://github.com/Jamersom-silva)
