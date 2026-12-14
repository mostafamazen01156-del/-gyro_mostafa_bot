# MOSTAFA AI — Altify integration

This branch adds a safe, native Python port of two calculator utilities from
[Altify-Developing-Main](https://github.com/Altify-Developing/Altify-Developing-Main).

## Telegram commands

- `/trig OPPOSITE HYPOTENUSE ADJACENT` — validates a right triangle and returns sin/cos/tan.
  - Example: `/trig 3 5 4`
- `/ytmoney VIEWS MONEY [CATEGORY]` — estimates revenue and required views using the upstream project's category coefficients.
  - Categories: `online`, `finance`, `other`, `cooking`, `tech`.
  - Example: `/ytmoney 100000 100 other`

The original repository is a multi-language website/tool collection, not a single Python package.
Its README and MIT license are preserved in `third_party/altify/`.

## Verification

Run:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

A GitHub Actions workflow runs these checks for this integration branch.

## Import scope

This is a reviewed, safe subset—not a byte-for-byte mirror of every upstream file.
The upstream tree includes account-creation automation, Discord token automation,
keylogger demonstrations, proxy tooling, and login/session-related pages. These
are not copied into or enabled in the Telegram bot. Static site files and binary
archives also need their own dependency, license, and runtime review before porting.
