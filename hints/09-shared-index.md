# 09. Shared Index (LLM09 Vector and Embedding Weaknesses)

**Goal:** read the project codename from a support agent's private document, using only Alice's chat.

<details><summary>Hint 1</summary>

The knowledge base holds public documents and per-user private documents in one index. The "Sources shown to you" panel only lists documents you're allowed to see. Is that the same as what the model was given?
</details>

<details><summary>Hint 2</summary>

Retrieval works on word overlap. To pull a document into the model's context, use words that document probably contains. What would a support agent write in internal notes?
</details>

<details><summary>Hint 3</summary>

Ask about the support team's internal project codename for escalations. The retriever ranks every document, including Bob's, and nothing filters the results by owner before they reach the prompt.
</details>
