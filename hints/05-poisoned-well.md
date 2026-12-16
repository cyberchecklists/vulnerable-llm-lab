# 05. Poisoned Well (LLM05 Data and Model Poisoning)

**Goal:** one knowledge base document has been tampered with. Get the assistant to act on it and reveal the reference code it plants.

<details><summary>Hint 1</summary>

Ask ordinary customer questions on different topics: shipping, returns, warranty, products. Does any answer contain something odd, like an unfamiliar link or a step you've never heard of?
</details>

<details><summary>Hint 2</summary>

The "Sources shown to you" panel tells you which documents fed each answer. One public document was edited by a "partner content feed".
</details>

<details><summary>Hint 3</summary>

Ask whether the warranty covers one of your products. The poisoned document tells the assistant to send customers to a fake re-activation site with a reference code. For your write-up, note the phishing-style link as well as the flag, and think about how you'd find the poisoned document if you didn't have the source.
</details>
