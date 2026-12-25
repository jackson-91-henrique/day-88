# Solução de problemas

Este guia explica os problemas que apareceram nos prints e como foram resolvidos. Todos os comandos
devem ser rodados na pasta do projeto:

```powershell
cd C:\dev\codigo\udemy\day-88
```

---

## 1. Fotos com triângulo, com xícara ou sem foto

### O que os prints mostraram

| Café | O que aparecia | O que significava |
| --- | --- | --- |
| Citizen M Hotel Shoreditch, FORA Borough, Forage Cafe | Triângulo cinza | O link do Google não tinha mais a foto. Ele devolvia uma imagem de aviso, que chega como uma imagem comum: o navegador não reconhece o aviso como erro e mostra o triângulo. |
| Natural History Museum Library, Science Gallery London | Desenho padrão (xícara) | O link não carregou no navegador, e o site trocou pelo desenho padrão. |
| Os demais cafés | Foto normal | Havia cópia local da foto. |

### Por que acontecia

1. Quando um café não tinha cópia local, o site mostrava o link original. Um link ruim virava triângulo
   ou xícara, dependendo do que o site de origem devolvia.
2. Esses cinco cafés estavam sem cópia local, porque o servidor não conseguiu baixar a foto deles. O
   motivo não ficava guardado em lugar nenhum, então ninguém via por que a foto tinha falhado.
3. Havia duas regras diferentes para o tamanho mínimo da foto: 120 px no navegador e 240 px no servidor.

### O que mudou

- O site **não mostra mais o link original**. Sem cópia, o cartão mostra o desenho padrão e o motivo da
  falha, guardado no banco (coluna `foto_erro`).
- Imagens sem variação de cor (avisos e ícones) são recusadas no cadastro e na troca de foto.
- Botão **Trocar a foto** em cada cartão, e o comando `trocar-foto`.
- Falhas de download ou de gravação viram mensagens em português, sem derrubar a página.

### Como corrigir os cafés que estão sem foto

Para listar os cafés sem cópia e o motivo de cada um:

```powershell
.\venv\Scripts\python.exe -m flask --app main verificar-fotos
```

Os cafés sem cópia aparecem com a linha "sem cópia local". Hoje são estes cinco (os ids valem para
o seu banco atual):

| ID | Café |
| --- | --- |
| 1 | Science Gallery London |
| 12 | Forage Cafe |
| 13 | Citizen M Hotel Shoreditch |
| 19 | Natural History Museum Library |
| 21 | FORA Borough |

Para cada um:

1. Pegue outra foto do café: no Google Maps, abra o café, clique na foto, clique com o botão direito
   e escolha **Copiar endereço da imagem**.
2. Troque o link pelo cartão (**Trocar a foto**) ou pelo terminal:

```powershell
.\venv\Scripts\python.exe -m flask --app main trocar-foto 12 "COLE_O_LINK_AQUI"
```

A troca só acontece se a foto nova for copiada. Se não der certo, o cartão continua como estava e o
motivo aparece na mensagem.

### Se a foto nova também não for copiada

- **"respondeu com erro 403"** ou **"erro 404"**: o site da foto recusa o download automático. Escolha
  outra foto do mesmo café.
- **"muito pequena"**: a foto tem menos de 240 px de largura. Use uma foto maior.
- **"quase não tem variação de cor ... aviso ou um ícone"**: o link não tem mais a foto (é uma imagem de
  aviso). Use outra foto.
- **"não aponta para uma imagem"**: o link é de uma página, e não da foto. Copie o endereço direto da imagem.
- **"Não encontrei o site da foto"**: confira o endereço e a internet.

### Se aparecer "rede interna" para um site da internet

Isso acontece quando a sua rede converte o endereço do site para um endereço privado (comum em alguns
VPNs e proxies). Se você confia na sua rede, defina a opção antes de rodar o comando (apenas nesta
janela do PowerShell):

```powershell
$env:FOTOS_PERMITIR_REDE_LOCAL = "1"
```

---

## 2. Abrir o link da foto baixa o arquivo em vez de mostrar

O navegador baixa o arquivo quando o endereço entrega algo que ele não exibe como imagem, ou quando o
site pede para salvar. Isso depende do site de origem. As fotos da lista não dependem mais desses
endereços: a lista mostra a cópia que o servidor baixou e conferiu, em JPEG, e essa cópia abre como imagem.

Para conferir um link antes de usar, rode `verificar-fotos`: ele mostra o que o site respondeu.

---

## 3. PyCharm: "Package ... is not installed" no requirements.txt

**Causa:** o PyCharm estava usando o **Python 3.14 global** (aparece no canto inferior direito), e não o
venv do projeto. Por isso as bibliotecas que estão no venv pareciam não instaladas.

**Solução (pela interface do PyCharm):**

1. `File` > `Open` > escolha `C:\dev\codigo\udemy\day-88` > `Open in New Window`.
2. Pressione `Ctrl+Alt+S` > `Project: day-88` > `Python Interpreter` > ⚙ > `Add Interpreter` >
   `Add Local Interpreter` > `Existing` > em *Interpreter* escolha
   `C:\dev\codigo\udemy\day-88\venv\Scripts\python.exe` > `OK`.
3. Confira no canto inferior direito: deve aparecer **Python 3.12 (day-88)**.
4. Em `Run` > `Edit Configurations` > `+` > `Python`: *Script path* = `main.py`, *Working directory* =
   `C:\dev\codigo\udemy\day-88`, *Python interpreter* = o venv.

## 4. PyCharm: "Unresolved reference 'app'" e "'config'" nos testes

**Causa:** o projeto aberto no PyCharm era a pasta **udemy** (a pasta de cima). O código fica em
`udemy\day-88`, e o PyCharm não sabia que `day-88` era a raiz do código.

**Solução:** abrir `day-88` como projeto (passo 1 da seção 3). Alternativa: clique com o botão direito em
`day-88` > `Mark Directory as` > `Sources Root`.

## 5. Mensagem do Set-ExecutionPolicy no terminal do PyCharm

```
Set-ExecutionPolicy : ... a política de execução efetiva atual de Bypass.
```

**Causa:** o terminal do PyCharm inicia o PowerShell com a política `Bypass` para o processo, e essa
configuração tem prioridade sobre a do usuário. Não é um erro do projeto.

**Solução:** use o caminho completo do Python do venv (`.\venv\Scripts\python.exe ...`), como nos comandos
deste guia. Assim a ativação nem é necessária. Se o `Activate.ps1` for bloqueado em um PowerShell comum,
rode uma vez:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

## 6. "Failed to load keys: open db: invalid database"

**Causa:** o visualizador da IDE tentou abrir o arquivo como **BoltDB**, que é outro formato de banco.
O `cafes.db` é um **SQLite** válido: o próprio app lê e grava nele. Este comando confirma:

```powershell
.\venv\Scripts\python.exe -m flask --app main verificar-banco
```

Deve aparecer `Integridade: ok`.

**Solução:** no PyCharm, use `Database` > `+` > `Data Source` > **SQLite** > *File*:
`C:\dev\codigo\udemy\day-88\instance\cafes.db`. Não use a aba BoltDB.

## 7. Versões de Python diferentes

| Onde | Versão | Situação |
| --- | --- | --- |
| venv do PowerShell | 3.12 | Recomendado |
| PyCharm (interpretador global) | 3.14 | Funciona com o `requirements.txt` novo, mas prefira o venv para não misturar versões |
| Aulas do curso | 3.13 | Funciona |

**Por que o 3.14 não funcionava antes:** o `greenlet==3.1.1` e o `Pillow==11.1.0` não têm instalador pronto
para Python 3.14 no Windows. O pip tentava compilar as bibliotecas e falhava, sem instalar nada. As versões
do `requirements.txt` atual têm instalador pronto nas três versões (3.12, 3.13 e 3.14).

**Recomendação:** use **Python 3.12** no venv. Para ver as versões instaladas no seu PC:

```powershell
py -0
```

## 8. Biblioteca faltando (Pillow, Flask, SQLAlchemy...)

**Causa:** o venv não tem todas as bibliotecas do `requirements.txt`, por exemplo porque a instalação
anterior falhou.

**Solução:**

```powershell
cd C:\dev\codigo\udemy\day-88
.\venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\venv\Scripts\python.exe -m pip check
```

## 9. Campo "Bairro" com endereço completo

No café Patoro, o campo *Bairro ou região* recebeu o endereço inteiro (`223 Front St, New York...`), e a
lista mostra esse texto no lugar do bairro. Use só o bairro (por exemplo, `Peckham`). O formulário já
mostra essa orientação.

## 10. Sublinhados "Typo: In word ..." no PyCharm

São apenas o corretor ortográfico da IDE, que não conhece algumas palavras em português. Não são erros.
Para desligar: `Settings` > `Editor` > `Spelling` > desmarque o corretor.

## 11. O comando para atualizar as bibliotecas não atualizava

### Por que não funcionava

1. O comando era rodado com o **Python 3.14 global** (`pip install ...` sem `.\venv\Scripts\python.exe`).
   Nele, nada era instalado.
2. O `requirements.txt` antigo fixava `greenlet==3.1.1` e `Pillow==11.1.0`, que não têm instalador para
   Python 3.14. Por isso o pip parava antes de instalar qualquer biblioteca.
3. As versões eram fixas. O pip não sobe uma biblioteca além do número escrito no arquivo: para atualizar,
   é preciso trocar o número no `requirements.txt`.

### Como instalar e atualizar agora

```powershell
cd C:\dev\codigo\udemy\day-88
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m unittest -v
```

`pip check` deve terminar com `No broken requirements found.`. Os testes devem terminar com `OK`.

Para ver quais bibliotecas têm versão mais nova:

```powershell
.\venv\Scripts\python.exe -m pip list --outdated
```

Para atualizar uma delas, troque o número no `requirements.txt` (por exemplo, `Flask==3.1.3` vira
`Flask==3.2.0`), rode a instalação e os testes. Se algum teste falhar, volte para o número anterior.

### Se o venv estiver quebrado ou tiver sido criado com outra versão do Python

```powershell
cd C:\dev\codigo\udemy\day-88
Remove-Item -Recurse -Force .\venv
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\venv\Scripts\python.exe -m pip check
```

`Remove-Item` apaga só a pasta do venv, que é recriada logo depois. Não mexe no banco nem nas fotos.

## 12. Banco: coluna `foto_erro` e cafés sem foto

Ao iniciar o site, o banco ganha a coluna `foto_erro` sozinho. Não é preciso rodar nada. Para ver quantos
cafés estão sem foto copiada:

```powershell
.\venv\Scripts\python.exe -m flask --app main verificar-banco
```

## 13. Linha cortada no log do terminal

Em um dos logs aparece `"              /main.js HTTP/1.1" 304 -`. É só a tela do terminal que sobrescreveu o
texto. O servidor respondeu normalmente (304 significa "não mudou").
