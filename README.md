# SGPG — Sistema de Gestão da Produtividade da GEI

Aplicação web para organizar as tarefas de uma gerência e de seus núcleos, acompanhando responsáveis, prazos, situação e indicadores de produtividade. Esta versão acompanha o Trabalho de Conclusão de Curso e destina-se à demonstração acadêmica e à avaliação do código pela banca.

## Tecnologias e requisitos

- Python 3.13
- Django 6.0 e SQLite
- ReportLab (relatórios em PDF)
- Celery (tarefas executadas no próprio processo, sem agendamento habilitado)
- HTML, CSS, JavaScript e Chart.js
- Acesso à internet na tela de detalhes da tarefa, que carrega o SweetAlert2 por CDN

As demais dependências e versões estão em [requirements.txt](requirements.txt).

## Módulos

| Módulo | Responsabilidade |
|---|---|
| `accounts` | Autenticação, usuários, papéis e permissões |
| `organizacao` | Núcleos e chefias |
| `categorias` | Categorias de tarefas |
| `tarefas` | Tarefas, aceites, comentários, histórico e relatório de produtividade |
| `notificacoes` | Notificações e preferências |
| `analytics` | Indicadores, gráficos e exportações |
| `auditoria` | Registro das ações dos usuários |
| `sgpg` | Configuração do projeto |

## Instalação e execução

O projeto não acompanha banco de dados. Os comandos abaixo, executados no PowerShell dentro da pasta do projeto, preparam o ambiente e criam um banco vazio.

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

### Primeiro usuário

Os usuários do SGPG são separados da conta técnica do Django Admin. Para criar o primeiro usuário do sistema, abra o console do Django:

```powershell
.\.venv\Scripts\python.exe manage.py shell
```

Cole o código abaixo, trocando a matrícula e o nome. A senha é solicitada em seguida.

```python
from getpass import getpass
from accounts.models import User
from organizacao.models import Nucleo

gerencia, _ = Nucleo.objects.get_or_create(nome="Gerência", defaults={"sigla": "GER"})
User.objects.create_user("sua_matricula", password=getpass("Senha: "), nome_demo="Seu Nome", papel="GERENTE", nucleo=gerencia, is_system_admin=True)
```

Saia com `exit()`. A opção `is_system_admin=True` libera também a Auditoria, sem conceder acesso ao Django Admin. Núcleos, categorias e os demais usuários são cadastrados pela própria interface.

### Iniciar

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001 --noreload
```

Acesse http://127.0.0.1:8001 e entre com a matrícula criada. Para encerrar, pressione Ctrl+C.

### Django Admin (opcional)

O comando abaixo cria um superusuário técnico, que entra por `/admin-login/` e utiliza somente o Django Admin; ele não dá acesso às telas do SGPG.

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

## Comandos operacionais

Executados com `.\.venv\Scripts\python.exe manage.py <comando>`:

| Comando | Função |
|---|---|
| `atualizar_status_atrasadas` | Marca como atrasadas as tarefas com prazo vencido |
| `verificar_prazos_tarefas` | Gera notificações de prazo |
| `limpar_notificacoes_antigas` | Remove notificações lidas antigas |

## Configuração

A configuração em `sgpg/settings.py` é local e acadêmica (modo de depuração, chave fixa e e-mails mantidos em memória) e não deve ser usada em produção.
