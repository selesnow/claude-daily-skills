# Повседневные навыки Claude Code

| Навык | Что делает |
|---|---|
| [telegram-check](skills/telegram-check/README.md) | сводка непрочитанного в личном Telegram, расшифровка голосовых |
| [call-translate](skills/call-translate/SKILL.md) | расшифровка и объяснение по-русски записей звонков на арабском и других языках |

## Установка

Нужен [Node.js](https://nodejs.org). Установщик [`skills`](https://github.com/vercel-labs/skills) спросит, для каких агентов ставить навыки:

```bash
npx skills add selesnow/claude-daily-skills -g
```

Все навыки сразу для Claude Code, Codex и Cursor, без вопросов:

```bash
npx skills add selesnow/claude-daily-skills -g -a claude-code codex cursor -s "*" -y
```

Только один навык:

```bash
npx skills add selesnow/claude-daily-skills -g -s telegram-check
```

Ключ `-g` ставит навыки для всех проектов; без него они попадут только в текущую папку. Обновить: `npx skills update -g`. Без Node.js: скопируйте папки из `skills/` в `~/.claude/skills/` (или в папку навыков вашего агента).

Для `telegram-check` после этого нужна [настройка](skills/telegram-check/README.md): зависимости, свои ключи Telegram и вход.
