# RentBasket Ku voice

Internal project name: FixFirst. Customers only hear **Ku**, RentBasket's personal WhatsApp agent.

This service answers a voice or typed call, follows a playbook, and then hands a formal call summary to Ku on WhatsApp. It does not send WhatsApp itself.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m ku_voice
```

Open http://localhost:7860.

- Type mode works with no key.
- Voice needs `SARVAM_API_KEY`. Speech-to-text is Sarvam `saaras:v4`. Speech is Sarvam `bulbul:v3`.
- After the call, the summary is posted to `KU_SUMMARY_URL` when that is set. Otherwise it stays in `data/outbox.json` for Ku to pick up.

## Playbooks

Drop a YAML file in `knowledge/playbooks/`. The service loads every file at startup. A file needs `id`, `appliance`, `entry`, and `nodes`. Optional `match` lists the words that select it. Restart after adding a file.

## Tests

```bash
.venv/bin/python -m pytest -q
```
