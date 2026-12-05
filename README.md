# Spain HQP / Blue Card renewal: an Agent Skill

A portable [Agent Skill](https://agentskills.io/specification) that walks you,
step by step, through **renewing a Spanish residence permit for highly
qualified professionals (HQP) or the EU Blue Card (Tarjeta azul-UE)** through
the UGE-CE electronic office, for the permit holder (MI-T) and for family
members (MI-F).

It checks your document list, reviews documents, forms and fee receipts
**before** you file (names, NRC, dates, salary vs. threshold, translations,
file names and sizes), guides each sede screen, verifies the acknowledgement
after filing, and explains what happens next (requerimiento, resolution, TIE).

> **Not legal advice.** Practical guidance compiled from official ministry
> pages and from people who went through the process. Official sources
> outrank this skill; fees, thresholds and screens change. See
> `skills/spain-hqp-bluecard-renewal/references/sources.md` for what was
> verified and when (last full check: December 2026).

> **Privacy.** The skill is written to keep identity documents local, to mask
> identifiers in reports and never to store them. Do not commit your own
> documents or case files. This repository's `.gitignore` excludes PDFs, images,
> office files, archives, certificate and key files and `*.private.json`. All
> examples here are synthetic.

## Install

The skill is the folder `skills/spain-hqp-bluecard-renewal/`. It follows the
open Agent Skills format (`SKILL.md` + `references/`, `scripts/`, `assets/`),
so any client that supports the format can use it.

| Where you work | How |
|---|---|
| **Any supported agent (quick way)** | `npx skills add temni/hqp-bc-skill`, then pick your agent (uses the open `skills` CLI) |
| **Claude Code** | copy the folder to `~/.claude/skills/` (all projects) or `.claude/skills/` (one project) |
| **Codex, Cursor, Gemini CLI, GitHub Copilot, OpenCode and other `.agents` clients** | copy the folder to `.agents/skills/` in your project (or your client's user-level skills folder; paths differ by client, check its docs) |
| **Claude app / claude.ai** | zip the skill folder (the folder itself at the top level) and upload it in the skills settings if your plan allows custom skills |
| **A chat app without skills support** | start a chat, paste the contents of `SKILL.md`, and attach the reference files you need (`references/*.md`); you lose the scripts, but the checklists and the review still work |

Optional helpers need Python 3.9+ (standard library only); `pypdf` or
`poppler-utils` improve PDF inspection.

## Use

Start a conversation and say what you need, in any language, for example:

- "I need to renew my Blue Card, it expires on 2027-02-20. Where do I start?"
- "Review my documents before I file. Here are the PDFs."
- "Здесь скриншот страницы sede, всё ли заполнено верно?"

The assistant leads one step at a time and asks for files or screenshots at
checkpoints. For a quick mechanical check of a case you can also run:

```bash
python3 skills/spain-hqp-bluecard-renewal/scripts/renewal_window.py 2027-02-20
cp skills/spain-hqp-bluecard-renewal/assets/intake-template.json my-case.private.json
python3 skills/spain-hqp-bluecard-renewal/scripts/check_case.py my-case.private.json
python3 skills/spain-hqp-bluecard-renewal/scripts/pdf_probe.py ./upload-folder
```

## What it covers, and what it doesn't

Covered: renewals under Ley 14/2013 handled by UGE-CE (HQP national and Blue
Card), titular and family (spouse, minor children), fee 790-038, forms
MI-T/MI-F and the designation of representative, sede filing, acknowledgements,
waiting period, requerimientos, and the TIE appointment steps.

Not covered (the skill says so and points to professional help): initial
applications and visas, employer or job changes, salary below the threshold,
permits expired for over 90 days, permits handled by provincial offices,
long-term residence, nationality, refusals and appeals, adult dependants and
unmarried partners beyond a pointer.

## Repository layout

```
skills/spain-hqp-bluecard-renewal/
├── SKILL.md              workflow and ground rules
├── references/           scenarios, checklists, review protocol, fee, forms, sede walkthrough, after filing, sources
├── scripts/              renewal_window.py, check_case.py, pdf_probe.py
├── assets/               intake template, synthetic example, report template
└── evals/                test cases with synthetic data
tests/                    unit tests for the helper scripts
```

## Contributing

Improvements are welcome, especially: a changed sede screen, a new fee or
threshold, a document the UGE asked for, or an edge case that worked.
Please cite the official page or describe the screen, keep the
`[Official] / [Guide] / [Observed]` tags honest, and **never include real
names, ID numbers, NRC or registration numbers, addresses or screenshots**.

Run the script tests:

```bash
python3 -m unittest discover -s tests -v
```

Validate before sending a pull request:

```bash
# install the reference validator from the agentskills project (see agentskills.io), then:
skills-ref validate skills/spain-hqp-bluecard-renewal
```

## License

MIT, see `LICENSE`.

---

# По-русски

**Навык (Agent Skill) для продления испанского ВНЖ категории HQP
(профессионал высокой квалификации) и EU Blue Card** через электронный офис
UGE-CE: для основного заявителя (MI-T) и членов семьи (MI-F).

Что делает: составляет список документов под ваш случай, **проверяет файлы,
формы и квитанции до подачи** (имена, NRC, даты, зарплата и порог, переводы,
имена и размер файлов), ведёт по экранам sede шаг за шагом, проверяет
подтверждение после подачи и объясняет, что дальше (requerimiento, решение,
TIE).

**Это не юридическая консультация.** Материал собран из официальных страниц
министерства и опыта людей, прошедших процедуру. Пошлины, порог зарплаты и
экраны меняются; что и когда проверялось, смотрите в
`skills/spain-hqp-bluecard-renewal/references/sources.md`.

**Приватность.** Навык не сохраняет документы и маскирует идентификаторы в
отчётах. Не коммитьте свои документы: `.gitignore` исключает PDF, картинки,
офисные файлы, архивы, файлы сертификатов и ключей и `*.private.json`. Все
примеры здесь вымышленные.

**Установка:** скопируйте папку `skills/spain-hqp-bluecard-renewal/` в
`~/.claude/skills/` (Claude Code) или в `.agents/skills/` (Codex, Cursor,
Gemini CLI, Copilot и др.), либо `npx skills add temni/hqp-bc-skill`. В приложении
Claude загрузите zip папки навыка в настройках навыков. Если в вашем чате нет
навыков, вставьте `SKILL.md` в начало диалога и приложите нужные файлы из
`references/`.

**Как пользоваться:** напишите, например: «Хочу продлить блю кард, срок
кончается 2027-02-20, с чего начать?» или «Проверь мои документы перед
подачей». Навык ведёт по одному шагу и просит файлы или скриншоты в
контрольных точках.

**Вне рамок навыка** (он честно скажет и направит к юристу): первичная подача
и визы, смена работодателя, зарплата ниже порога, просрочка больше 90 дней,
отказы и обжалования.
