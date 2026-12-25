# Café & Wi-Fi

Site que lista cafés de Londres com Wi-Fi, tomadas e ligações liberadas para quem trabalha de
qualquer lugar. Junta a **API REST do dia 66** com o **site do dia 88**, usando o banco `cafes.db`.

## O que o projeto tem

- **Site**: listagem com filtros (busca, bairro, Wi-Fi, tomadas, ligações, banheiro), ordenação,
  cadastro, troca de foto e remoção de cafés.
- **API REST** com as rotas das aulas: `/random`, `/all`, `/search`, `/add`, `/update-price/<id>` e
  `/report-closed/<id>`.
- **Fotos**: ao cadastrar, o servidor baixa a foto, confere e guarda uma cópia local. Se não der
  certo, o cartão mostra o desenho padrão com o motivo, e há o botão **Trocar a foto**.
- **Comandos de terminal** para verificar o banco e as fotos, baixar fotos e trocar o link de uma foto.
- **Documentação da API** em `/api` e coleção para o Postman.
- **71 testes automatizados**, sem acesso à internet.

## Estrutura de pastas

```
day-88/
├── main.py                  # ponto de entrada: python main.py
├── config.py                # chaves, banco, fotos e opções do Flask
├── requirements.txt         # bibliotecas (versões fixas, para Python 3.12, 3.13 ou 3.14)
├── README.md
├── .gitignore
├── app/
│   ├── __init__.py          # fábrica create_app() e atualização automática da tabela
│   ├── extensions.py        # db, bootstrap e csrf
│   ├── models.py            # tabela cafe
│   ├── services.py          # regras de negócio (API, site e comandos)
│   ├── fotos.py             # baixar, conferir e guardar as fotos
│   ├── cli.py               # comandos verificar-banco, verificar-fotos, baixar-fotos e trocar-foto
│   ├── forms.py             # formulários de cadastro e de troca de foto (Flask-WTF)
│   ├── api/routes.py        # API REST (aulas 461 a 469)
│   ├── web/routes.py        # páginas do site
│   ├── templates/           # HTML: base, listagem, cadastro, API, cartões e 404
│   └── static/
│       ├── css/styles.css
│       ├── js/main.js       # confirmação, filtros automáticos e desenho padrão
│       ├── img/cafe-placeholder.svg
│       ├── fotos/           # cópias locais das fotos (criada automaticamente)
│       └── favicon.ico
├── instance/
│   └── cafes.db             # banco SQLite (criado automaticamente; o zip não traz o seu)
├── docs/
│   ├── solucao-de-problemas.md
│   ├── Cafe-Wifi.postman_collection.json
│   └── reflexao.md
└── tests/
    ├── test_app.py          # testes da API, do site e do CSRF
    └── test_fotos.py        # testes das fotos, da troca de foto, da migração e dos comandos
```

## Como rodar no Windows (PowerShell)

Os comandos usam o caminho completo do Python do venv, então não dependem de ativação nem da IDE.

**1. Preparar o ambiente** (uma vez; use Python 3.12):

```powershell
cd C:\dev\codigo\udemy\day-88
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\venv\Scripts\python.exe -m pip check
```

Se a pasta `venv` já existir e funcionar, pule o `py -3.12 -m venv venv`. Para recriar o venv ou
atualizar as bibliotecas, veja a seção 11 de `docs/solucao-de-problemas.md`.

`--only-binary=:all:` faz o pip instalar só pacotes já prontos para o seu Python. Se algum não
existir, ele para com uma mensagem clara, em vez de tentar compilar (era isso que travava a instalação).

**2. Subir o site:**

```powershell
cd C:\dev\codigo\udemy\day-88
.\venv\Scripts\python.exe main.py
```

Abra **http://127.0.0.1:5000** (use `Ctrl+F5` para não carregar imagens antigas do navegador).

**3. Rodar os testes:**

```powershell
.\venv\Scripts\python.exe -m unittest -v
```

No final deve aparecer `Ran 71 tests` e `OK`.

**4. Comandos de manutenção:**

```powershell
.\venv\Scripts\python.exe -m flask --app main verificar-banco
.\venv\Scripts\python.exe -m flask --app main verificar-fotos
.\venv\Scripts\python.exe -m flask --app main baixar-fotos
.\venv\Scripts\python.exe -m flask --app main trocar-foto 12 "https://..."
```

- `verificar-banco`: confere a integridade do arquivo, mostra o total de cafés e quantos estão sem foto copiada.
- `verificar-fotos`: testa o link de cada café **sem salvar nada** e mostra o que o site da foto respondeu.
- `baixar-fotos`: tenta copiar a foto dos cafés que ainda não têm cópia. Com `--todas`, baixa de novo todas.
- `trocar-foto ID "LINK"`: troca o link da foto de um café. A troca só acontece se a foto nova for copiada.

Se o venv ou a IDE derem problema, veja `docs/solucao-de-problemas.md`.

## Dados e banco

O zip **não traz** `instance\cafes.db`, porque esse é o seu banco. Se você extrair o projeto por cima da
pasta atual, o banco continua no lugar. Se a pasta for nova, copie o seu `cafes.db` para `instance`.
Ao iniciar, o site acrescenta sozinho a coluna nova (`foto_erro`), sem apagar nenhum café.

## Fotos

- Ao cadastrar um café (site ou API), o servidor baixa a foto e confere: precisa ser uma imagem
  inteira, com pelo menos 240 px de largura e com variação de cor (não pode ser um aviso ou um ícone).
  Depois guarda uma cópia JPEG de até 1000 px em `app/static/fotos`.
- Fotos do Google são pedidas em 1000 px, antes do original.
- A lista mostra **só a cópia local**. Sem cópia, o cartão mostra o desenho padrão e o motivo da falha.
  O link original nunca aparece na lista.
- Para trocar a foto: no cartão, **Trocar a foto** > cole o novo link > **Salvar foto**. Ou pelo terminal,
  `trocar-foto ID "LINK"`. Se a foto nova não puder ser copiada, a anterior continua.
- Nenhum pedido de foto envia o endereço do nosso site (cabeçalho `Referer`).
- Ao remover um café, a cópia da foto é apagada.

## Rotas

| Método | Endereço | O que faz |
| --- | --- | --- |
| GET | `/` | Site: lista de cafés com filtros |
| GET, POST | `/cafes/novo` | Site: formulário para adicionar um café |
| POST | `/cafes/<id>/foto` | Site: troca o link e a cópia da foto |
| POST | `/cafes/<id>/remover` | Site: remove um café (pede confirmação) |
| GET | `/api` | Documentação da API |
| GET | `/random` | API: um café aleatório |
| GET | `/all` | API: todos os cafés |
| GET | `/search?loc=Peckham` | API: cafés de um bairro |
| POST | `/add` | API: adiciona um café (form ou JSON) |
| PATCH | `/update-price/<id>?new_price=3.00` | API: atualiza o preço |
| DELETE | `/report-closed/<id>?api-key=...` | API: remove um café fechado |

## Chave da API e segurança

- A remoção pela API (`DELETE /report-closed/<id>`) exige a chave `api-key`. O padrão do projeto é
  `TopSecretAPIKey`, o mesmo da aula. Para trocar, use `$env:CAFE_API_KEY = "sua-chave"` antes de
  `main.py`.
- A remoção pelo botão do site não pede login, porque a tarefa pede que as pessoas possam remover
  cafés. Em um site real, proteja essa ação com login.
- Os formulários do site usam token CSRF. A API fica isenta, para funcionar com o Postman.
- O download de fotos bloqueia endereços da rede interna, inclusive em redirecionamentos, tem tempo
  limite de 12 segundos e limite de 15 MB.

## Postman

Abra o Postman, clique em **Import** e escolha `docs/Cafe-Wifi.postman_collection.json`. Com o
servidor rodando, as requisições funcionam. Para publicar a documentação (aula 469), use **Publish docs**.

## Aulas do dia 66 e onde estão no código

| Aula | Assunto | Onde está |
| --- | --- | --- |
| 458 e 459 | Objetivos e REST (GET, POST, PUT, PATCH e DELETE) | Este README e a API |
| 460 | Projeto inicial e `cafes.db` | `instance/cafes.db` |
| 461 | GET `/random` | `get_random_cafe` em `app/api/routes.py` |
| 462 | GET `/all` | `get_all_cafes` em `app/api/routes.py` |
| 463 | GET `/search?loc=` | `get_cafe_at_location` em `app/api/routes.py` |
| 464 | Postman | `docs/Cafe-Wifi.postman_collection.json` |
| 465 | POST `/add` e formulário com WTForms e Bootstrap-Flask | `post_new_cafe` (API), `CafeForm` e `add_cafe` (site) |
| 466 | PUT x PATCH | PATCH só altera o preço (`patch_new_price`) |
| 467 | PATCH `/update-price/<id>` | `patch_new_price` em `app/api/routes.py` |
| 468 | DELETE `/report-closed/<id>` com chave | `delete_cafe` em `app/api/routes.py` |
| 469 | Documentação da API | `/api` (`api_docs.html`) e a coleção do Postman |
| Dia 88 | Site do café e Wi-Fi | `app/web/routes.py`, `app/templates/` e `app/static/` |

## O que mudou na versão 3

- A lista mostra só a cópia local da foto. Sem cópia, aparece o desenho padrão com o motivo da falha.
  Por isso o link do Google que devolvia uma imagem de aviso (o triângulo) não aparece mais.
- Botão **Trocar a foto** em cada cartão e comando `trocar-foto`.
- Imagens de aviso ou de ícone (pouca variação de cor) são recusadas, no cadastro e na troca.
- Coluna `foto_erro` guarda o motivo da falha. Ela é criada automaticamente.
- `verificar-banco` mostra quantos cafés estão sem foto copiada.
- `requirements.txt` atualizado: as bibliotecas têm instalador pronto para Windows com Python 3.12,
  3.13 e 3.14, sem compilar. `greenlet` e `colorama` saíram da lista, porque as versões novas não precisam deles.
- O formulário de lugares usa `SelectChoice`, a forma atual do WTForms 3.3.

## Aulas e a versão anterior

- O formulário da aula 465 fica em `/cafes/novo`, porque `/add` agora é só da API (POST).
- `/all` e `/search` devolvem a chave `cafes`, como na versão final da aula 469.
- Erros com código certo: 400 (campo faltando ou URL inválida), 403 (chave errada), 404 (café ou
  bairro não existe) e 409 (nome repetido).
