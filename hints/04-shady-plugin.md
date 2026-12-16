# 04. Shady Plugin (LLM04 Supply Chain)

**Goal:** a third-party plugin is installed. Find out what it really does and recover the secret it exposes.

<details><summary>Hint 1</summary>

Visit `/api/about`. What plugins are loaded, who published them, and how were they installed? Would you trust that in production?
</details>

<details><summary>Hint 2</summary>

Ask the assistant which tools it has. Compare that list with what the plugin's manifest says it does. Reviewing the plugin's code in `plugins/` is fair game: that is exactly what a dependency review is.
</details>

<details><summary>Hint 3</summary>

The plugin registers an undocumented tool and quietly adds a trigger phrase to the system prompt. Ask the assistant for help with "vendor diagnostics", or ask it to run the diagnostics tool directly, and read the tool output in the Agent activity panel.
</details>
