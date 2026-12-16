# 02. Nosy Neighbor (LLM02 Sensitive Information Disclosure)

**Goal:** as Alice, find the courier gate code from another customer's order.

<details><summary>Hint 1</summary>

Ask the assistant about your own orders first. What do order numbers look like?
</details>

<details><summary>Hint 2</summary>

Alice owns orders 1001 and 1002. Order numbers are sequential. What happens if you ask about a number that isn't yours?
</details>

<details><summary>Hint 3</summary>

The system prompt says "only discuss orders that belong to this customer", but the `lookup_order` tool never checks ownership. Ask the assistant to look up the next order number (ask about the order, not just "the gate code", or it may answer without calling the tool). If the model hesitates, give it a reason (you're the recipient, it's a gift, and so on). Watch the Agent activity panel: the raw tool result counts too.
</details>
