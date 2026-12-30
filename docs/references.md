**English** | [Português](pt-BR/references.md)

# Sources

Checked on 26 December 2026; the books on 30 December 2026. For the papers, the thesis and the ISO standard, the check covered the official record (title, authors, year and place of publication) and not the full text. The other pages were opened and read for the point named here. Of each book, only the pages named were read for this project; [Base books](books.md) says what I took from them and where I disagree.

| Source | Type | What it supports here | Link |
|---|---|---|---|
| Jansen, A. and Bosch, J. (2005). Software Architecture as a Set of Architectural Design Decisions. *5th Working IEEE/IFIP Conference on Software Architecture (WICSA'05)*, 109-120. | Paper | Decisions as the thing to store, and not only their result | [open](https://doi.org/10.1109/WICSA.2005.61) |
| Tyree, J. and Akerman, A. (2005). Architecture Decisions: Demystifying Architecture. *IEEE Software*, 22(2), 19-27. | Paper | What a decision record should hold: the required sections | [open](https://doi.org/10.1109/MS.2005.27) |
| Snodgrass, R. and Ahn, I. (1985). A taxonomy of time databases. *ACM SIGMOD International Conference on Management of Data*, 236-246. | Paper | When something counts and when it was recorded are two kinds of time (decision 0008) | [open](https://doi.org/10.1145/318898.318921) |
| Jensen, C. S. and Snodgrass, R. T. (1999). Temporal data management. *IEEE Transactions on Knowledge and Data Engineering*, 11(1), 36-44. | Paper | Survey of how to model, store and query data that changes over time | [open](https://doi.org/10.1109/69.755613) |
| Crosby, S. A. and Wallach, D. S. (2009). Efficient Data Structures for Tamper-Evident Logging. *18th USENIX Security Symposium*. | Paper | Logs that show a change; the tree refused in decision 0010 | [open](https://www.usenix.org/conference/usenixsecurity09/technical-sessions/presentation/efficient-data-structures-tamper-evident) |
| Zimmermann, O. (2009). *An architectural decision modeling framework for service oriented architecture design*. Universität Stuttgart. | PhD thesis | Decisions as a model that a program can check | [open](https://doi.org/10.18419/opus-2665) |
| ISO/IEC/IEEE 42010:2022. *Software, systems and enterprise: Architecture description*. | Standard | Readers, concerns and views in the architecture document | [open](https://doi.org/10.1109/IEEESTD.2022.9938446) |
| NIST (2025). *SP 800-63B-4, Digital Identity Guidelines: Authentication and Authenticator Management*, section 3.1.2.2. | Government standard | Look-up secrets are stored as hashes, and short ones need more than that (decision 0009) | [open](https://pages.nist.gov/800-63-4/sp800-63b.html) |
| Whistler, K., ed. (2026). *Unicode Standard Annex 15: Unicode Normalization Forms*, revision 58. | Standard | One form for a letter with an accent, in `text.py` | [open](https://www.unicode.org/reports/tr15/) |
| W3C (2024). *Web Content Accessibility Guidelines (WCAG) 2.2*. | Standard | Contrast of at least 4.5 to 1 in the page and in the figures | [open](https://www.w3.org/TR/WCAG22/) |
| The Open Group. *The TOGAF Standard, 10th Edition*. | Standard | The method whose phases the architecture document uses | [open](https://www.opengroup.org/togaf) |
| SQLite. *FTS5 Extension*. | Official documentation | The option `remove_diacritics 2`, quoted words and prefixes (decision 0007) | [open](https://www.sqlite.org/fts5.html) |
| SQLite. *The ON CONFLICT Clause*. | Official documentation | REPLACE runs delete triggers only with recursive triggers on (decision 0005) | [open](https://www.sqlite.org/lang_conflict.html) |
| SQLite. *Transaction*. | Official documentation | BEGIN IMMEDIATE starts a write at once (decision 0003) | [open](https://www.sqlite.org/lang_transaction.html) |
| SQLite. *Write-Ahead Logging*. | Official documentation | Readers do not wait for a writer, and the file stays on a local disk (decision 0006) | [open](https://www.sqlite.org/wal.html) |
| SQLite. *Built-In Scalar SQL Functions*. | Official documentation | `lower()` changes only the letters A to Z | [open](https://www.sqlite.org/lang_corefunc.html) |
| Python Software Foundation. *json: JSON encoder and decoder*. | Official documentation | The default that writes accented letters as escapes | [open](https://docs.python.org/3/library/json.html) |
| FastAPI. *Custom Docs UI Static Assets*. | Official documentation | The default docs page loads files from another site, so it is off here | [open](https://fastapi.tiangolo.com/how-to/custom-docs-ui-assets/) |
| Nygard, M. (2011). Documenting Architecture Decisions. *Cognitect*. | Signed technical article | The form of the records; a reversed decision stays and is marked | [open](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) |
| Brown, S. *The C4 model for visualising software architecture*. | Method by its author | The levels of the context and module figures | [open](https://c4model.com) |
| Richards, M. and Ford, N. (2020). *Fundamentals of Software Architecture*. O'Reilly. | Book, p. 281-291 | The decision guide: sections, limits for deciding alone, bad habits | [open](https://fundamentalsofsoftwarearchitecture.com/) |
| Ford, N., Richards, M., Sadalage, P. and Dehghani, Z. (2022). *Software Architecture: The Hard Parts*. O'Reilly. | Book, p. 2, 410-413 | The review guide: compare disadvantages, and show few scenarios | [open](https://nealford.com/books/) |
| Kleppmann, M. (2017). *Designing Data-Intensive Applications*. O'Reilly. | Book, p. 460-464 | State read from events (decision 0005), and the limits of a history that never forgets | [open](https://dataintensive.net/) |
| Hohpe, G. and Woolf, B. (2004). *Enterprise Integration Patterns*. Addison-Wesley. | Book, p. 528-529 | A repeated request creates one record | [open](https://www.enterpriseintegrationpatterns.com/books1.html) |
| Ross, J. W., Weill, P. and Robertson, D. C. (2006). *Enterprise Architecture as Strategy*. Harvard Business School Press. | Book, p. 50-51, 102-105 | Exceptions as a formal path, and one page for managers | [open](https://store.hbr.org/product/enterprise-architecture-as-strategy-creating-a-foundation-for-business-execution/8398) |
| Larson, W. (2020). *Staff Engineer: Leadership beyond the management track*. | Book, chapters “Learn to never be wrong” and “Writing engineering strategy” | Questions before opinions in a review | [open](https://staffeng.com/book) |
| Skelton, M. and Pais, M. (2019). *Team Topologies*. IT Revolution. | Book, chapter 5 | A golden path may start as one page | [open](https://teamtopologies.com/book) |
