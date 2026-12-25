# Momento de reflexão: Café & Wi-Fi (dia 88)

> Este é um **rascunho**. A reflexão é sua, então troque os trechos entre colchetes pela sua
> experiência real antes de entregar.

**1. Como abordei o projeto?**
Comecei lendo tudo antes de escrever código: os 12 zips (458 a 469), o `cafes.db`, o `66.txt` e
a página de referência. Separei o que era código da API, o que era o site da aula 465 e o que
eram anotações de aula. Depois juntei tudo em uma aplicação só, com regras de negócio compartilhadas
entre a API e o site, e escrevi testes para conferir cada rota.

**2. O que foi difícil?**
Juntar a API (que responde em JSON e não usa token CSRF) com o formulário do site (que usa
token CSRF). Resolvi separando as rotas: `/add` ficou para a API e o formulário passou para
`/cafes/novo`. Também foi difícil que as mensagens do formulário saíssem em inglês, porque o
Flask-WTF só traduz com o Flask-Babel. [Acrescente o que foi difícil para você.]

**3. O que foi fácil?**
Consultar e salvar dados com SQLAlchemy, porque o padrão já tinha sido visto nas aulas. O banco
`cafes.db` já vinha pronto, com o mesmo esquema da API. [Acrescente o que foi fácil para você.]

**4. Como eu poderia melhorar no próximo projeto?**
Escrever os testes antes de terminar as rotas, e não depois. Testar o visual no navegador desde o
início, e não só pelo código. [Acrescente o que você faria diferente.]

**5. Qual foi o maior aprendizado?**
Separar as regras de negócio (`services.py`) das rotas. Com isso, a API e o site usam a mesma
lógica e os testes ficam simples. [Troque pelo seu aprendizado.]

**6. O que eu faria diferente se fizesse este projeto de novo?**
Colocaria login para a remoção de cafés e usaria migrações (Flask-Migrate) para mudanças no banco.
Também publicaria a documentação no Postman logo depois de criar a coleção.
