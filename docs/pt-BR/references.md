[English](../references.md) | **Português**

# Fontes

Conferidas em 26 de dezembro de 2026. Para os artigos, a tese e a norma ISO, a conferência cobriu o registro oficial (título, autores, ano e local de publicação), e não o texto completo. As outras páginas foram abertas e lidas no ponto citado aqui.

| Fonte | Tipo | O que sustenta aqui | Link |
|---|---|---|---|
| Jansen, A. and Bosch, J. (2005). Software Architecture as a Set of Architectural Design Decisions. *5th Working IEEE/IFIP Conference on Software Architecture (WICSA'05)*, 109-120. | Artigo científico | Decisões como aquilo que se guarda, e não só o seu resultado | [abrir](https://doi.org/10.1109/WICSA.2005.61) |
| Tyree, J. and Akerman, A. (2005). Architecture Decisions: Demystifying Architecture. *IEEE Software*, 22(2), 19-27. | Artigo científico | O que um registro de decisão deve conter: as seções obrigatórias | [abrir](https://doi.org/10.1109/MS.2005.27) |
| Snodgrass, R. and Ahn, I. (1985). A taxonomy of time databases. *ACM SIGMOD International Conference on Management of Data*, 236-246. | Artigo científico | Quando algo vale e quando foi registrado são dois tipos de tempo (decisão 0008) | [abrir](https://doi.org/10.1145/318898.318921) |
| Jensen, C. S. and Snodgrass, R. T. (1999). Temporal data management. *IEEE Transactions on Knowledge and Data Engineering*, 11(1), 36-44. | Artigo científico | Panorama de como modelar, guardar e consultar dados que mudam no tempo | [abrir](https://doi.org/10.1109/69.755613) |
| Crosby, S. A. and Wallach, D. S. (2009). Efficient Data Structures for Tamper-Evident Logging. *18th USENIX Security Symposium*. | Artigo científico | Registros que revelam uma mudança; a árvore recusada na decisão 0010 | [abrir](https://www.usenix.org/conference/usenixsecurity09/technical-sessions/presentation/efficient-data-structures-tamper-evident) |
| Zimmermann, O. (2009). *An architectural decision modeling framework for service oriented architecture design*. Universität Stuttgart. | Tese de doutorado | Decisões como um modelo que um programa pode conferir | [abrir](https://doi.org/10.18419/opus-2665) |
| ISO/IEC/IEEE 42010:2022. *Software, systems and enterprise: Architecture description*. | Norma | Leitores, preocupações e visões no documento de arquitetura | [abrir](https://doi.org/10.1109/IEEESTD.2022.9938446) |
| NIST (2025). *SP 800-63B-4, Digital Identity Guidelines: Authentication and Authenticator Management*, section 3.1.2.2. | Norma de governo | Segredos de consulta são guardados como hash, e os curtos exigem mais do que isso (decisão 0009) | [abrir](https://pages.nist.gov/800-63-4/sp800-63b.html) |
| Whistler, K., ed. (2026). *Unicode Standard Annex 15: Unicode Normalization Forms*, revision 58. | Norma | Uma só forma para a letra com acento, em `text.py` | [abrir](https://www.unicode.org/reports/tr15/) |
| W3C (2024). *Web Content Accessibility Guidelines (WCAG) 2.2*. | Norma | Contraste de pelo menos 4,5 para 1 na página e nas figuras | [abrir](https://www.w3.org/TR/WCAG22/) |
| The Open Group. *The TOGAF Standard, 10th Edition*. | Norma | O método cujas fases o documento de arquitetura usa | [abrir](https://www.opengroup.org/togaf) |
| SQLite. *FTS5 Extension*. | Documentação oficial | A opção `remove_diacritics 2`, palavras entre aspas e prefixos (decisão 0007) | [abrir](https://www.sqlite.org/fts5.html) |
| SQLite. *The ON CONFLICT Clause*. | Documentação oficial | REPLACE só aciona gatilhos de exclusão com gatilhos recursivos ligados (decisão 0005) | [abrir](https://www.sqlite.org/lang_conflict.html) |
| SQLite. *Transaction*. | Documentação oficial | BEGIN IMMEDIATE inicia a escrita na hora (decisão 0003) | [abrir](https://www.sqlite.org/lang_transaction.html) |
| SQLite. *Write-Ahead Logging*. | Documentação oficial | Leituras não esperam a escrita, e o arquivo fica em um disco local (decisão 0006) | [abrir](https://www.sqlite.org/wal.html) |
| SQLite. *Built-In Scalar SQL Functions*. | Documentação oficial | `lower()` muda só as letras de A a Z | [abrir](https://www.sqlite.org/lang_corefunc.html) |
| Python Software Foundation. *json: JSON encoder and decoder*. | Documentação oficial | O padrão que grava letras acentuadas como escapes | [abrir](https://docs.python.org/3/library/json.html) |
| FastAPI. *Custom Docs UI Static Assets*. | Documentação oficial | A página padrão de documentação carrega arquivos de outro site, por isso está desligada aqui | [abrir](https://fastapi.tiangolo.com/how-to/custom-docs-ui-assets/) |
| Nygard, M. (2011). Documenting Architecture Decisions. *Cognitect*. | Artigo técnico assinado | A forma dos registros; uma decisão revertida fica e é marcada | [abrir](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) |
| Brown, S. *The C4 model for visualising software architecture*. | Método, pelo autor | Os níveis das figuras de contexto e de módulos | [abrir](https://c4model.com) |
