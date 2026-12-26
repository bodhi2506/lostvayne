# Security

Lostvayne can open programs, change files and start other agents, so its limits are written in code and not left to a model.

- **Only this PC.** The server listens on `127.0.0.1`. Every route checks where a request comes from, against other web pages and DNS rebinding.
- **Secrets stay in `env/`.** Git ignores that folder. `scripts/check_public.py` looks for keys, tokens, mail addresses, private paths and
  recordings before anything is published, and the same check runs on GitHub.
- **Asked first.** Sending, deleting, downloading, commands, and changes by MCP servers wait for your yes. Reading arXiv and YouTube
  transcripts may be allowed to run alone; that is a setting.
- **An echo approves nothing.** A "yes" right after a question that had the word "yes" in it is not accepted, because it may be its own voice.
- **Never by hand.** No typing or clicking in command windows, password and banking windows, or its own approval pop-ups.
- **Mute is real.** The mute button closes every microphone, and Windows shows it as not in use.

Found a problem? Please open a private security advisory on GitHub (Security, Report a vulnerability) instead of a public issue.
