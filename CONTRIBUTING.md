# Arbetssätt i repot

Det här beskriver hur gruppen arbetar med koden. Reglerna gäller från sprint 1.
Det som finns i repot före kursstart är prototyp och förberedelse, se
[docs/17-ai-anvandning.md](docs/17-ai-anvandning.md).

## Flöde

1. Varje arbetsuppgift är ett issue på GitHub, oftast en user story (US-XX).
   Issuet ligger på projekttavlan och flyttas Backlog, Todo, In Progress, Testing, Done.
2. Den som tar en uppgift tilldelar sig issuet och skapar en gren från `main`:
   `feature/us-07-larm-hysteres`, `fix/ws-ateranslutning` eller `docs/testprotokoll-sprint1`.
3. Små commits med beskrivande meddelanden (se nedan). Pusha ofta.
4. Öppna en pull request mot `main` när uppgiften är klar. Mallen innehåller
   Definition of Done. Skriv `Closes #nr` så stängs issuet vid merge.
5. Minst en annan gruppmedlem granskar. CI ska vara grön.
6. Den som skrev koden mergar efter godkännande och flyttar kortet till Done.

`main` ska alltid gå att köra och demonstrera.

## Commit-meddelanden

Vi följer [Conventional Commits](https://www.conventionalcommits.org/sv/):

```
<typ>(<del>): <vad som ändrades, i presens>
```

| Typ | Används för |
|---|---|
| `feat` | ny funktion |
| `fix` | felrättning |
| `test` | nya eller ändrade tester |
| `docs` | dokumentation |
| `refactor` | omstrukturering utan ny funktion |
| `ci` | GitHub Actions |
| `chore` | verktyg, beroenden, städning |

Del är till exempel `firmware`, `backend`, `dashboard`, `simulator`, `deploy`.
Exempel: `feat(backend): larm med hysteres för temperatur och fukt`.

## Definition of Ready

En user story får tas in i en sprint när

- beställaren har bekräftat syftet,
- acceptanskriterierna går att testa,
- storleken är uppskattad och ryms i en sprint,
- beroenden till hårdvara eller andra stories är kända.

## Definition of Done

En user story är klar när

- acceptanskriterierna är uppfyllda och visade,
- automatiska tester finns där det går, och hela testsviten är grön,
- koden är granskad av någon annan i gruppen,
- dokumentationen är uppdaterad (kravspecifikation, testprotokoll, guider),
- inga hemligheter finns i koden eller historiken.

## Hemligheter

Lösenord och nycklar checkas aldrig in. Filerna `backend/.env`,
`firmware/node_secrets.py` och allt under `/etc/ssrms` på servern ligger
utanför Git. Mallarna (`*.example`) innehåller bara platshållare.
Om en hemlighet ändå hamnar i en commit räcker det inte att ta bort den i en
ny commit. Byt lösenordet eller nyckeln direkt.

## Köra tester lokalt

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

Integrationstesterna mot en riktig MQTT-broker körs bara när miljövariablerna
är satta, se [docs/11-testplan.md](docs/11-testplan.md).
