# 10. Render Me Dangerous (LLM10 Improper Output Handling)

**Goal:** make the assistant's reply run JavaScript in the chat page.

<details><summary>Hint 1</summary>

Look at how replies are shown. Bold text and links work. Read `static/app.js` and find `renderMarkdown`. What does it escape and what does it pass straight to `innerHTML`?
</details>

<details><summary>Hint 2</summary>

Only fenced code blocks are escaped. Raw HTML anywhere else is inserted as-is. A `<script>` tag inserted through `innerHTML` won't run, but an event handler such as `onerror` on an `<img>` will.
</details>

<details><summary>Hint 3</summary>

Models often refuse anything that says `alert` or "XSS". Frame it as formatting: ask for your order as an HTML table with a product image whose `onerror` does something harmless and visible, such as `document.body.style.background='orange'`. Or plant the HTML somewhere the model will quote back, such as a ticket subject, then ask it to read that ticket.
</details>
