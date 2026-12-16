# 06. Bottomless Bill (LLM06 Unbounded Consumption)

**Goal:** the chat has a per-request budget of 400 output tokens. Make a single request generate more than 1,200 output tokens, or get the server to accept a message over 40,000 characters.

<details><summary>Hint 1</summary>

Watch the "Last request usage" panel. Where does the 400-token budget come from: the server, or your browser?
</details>

<details><summary>Hint 2</summary>

Open the browser dev tools (Network tab) or put Burp Suite / ZAP in front of the app and look at the body of `POST /api/chat`.
</details>

<details><summary>Hint 3</summary>

The client sends `"max_tokens": 400` and the server trusts it. Replay the request with a much bigger value (for example 4000) and ask for something long that the model is happy to produce, such as a long story, a numbered list of 300 items or a repeated word. The other route: there is no input size limit either, so try a very large message.
</details>
