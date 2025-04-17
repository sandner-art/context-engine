**1. Run a command for generation?**

*   **Yes, initially.** FastAPI automatically generates an OpenAPI specification (usually at `/openapi.json` when the server is running) based on your Python code (routes, path parameters, request bodies, response models, and docstrings).
*   You can use a tool to convert this OpenAPI spec into Markdown. A good option specifically for FastAPI is `fastapi-offline`.
    *   **Install it:** `pip install fastapi-offline` (or add it to your dev dependencies in `pyproject.toml` with Poetry: `poetry add --group dev fastapi-offline`).
    *   **Generate:** While your FastAPI server is running (e.g., `python -m context_engine.api.main`), run this command in your terminal from the project root:
        ```bash
        fastapi-offline http://127.0.0.1:8000/openapi.json --out docs/api_generated.md
        ```
        *(Note: I'm outputting to `api_generated.md` first - see point 3 below).*

**2. Should I do this and then add comments?**

*   **Absolutely YES.** The auto-generated documentation provides the *structure* and *technical details* (endpoints, methods, parameters, schemas). It's often missing the crucial *human* element:
    *   **Context/Purpose:** *Why* does this endpoint exist? What is its role?
    *   **Usage Examples:** Simple `curl` examples, Python `requests` examples, or just explanations of typical request bodies.
    *   **Nuances:** Are there side effects? Specific error conditions to be aware of?
    *   **WebSocket Details:** Auto-generation tools often handle WebSockets less thoroughly than standard HTTP endpoints. You'll definitely need to manually document the `/ws/events` endpoint, its purpose, and the structure/types of events it broadcasts.
*   Think of the generated file as a starting scaffold. You then edit it to add explanations, examples, and clarifications.

**3. After I run this again it gets overwritten?**

*   **Yes, this is the main challenge.** If you run the generation command again pointed directly at `docs/api.md`, it **will overwrite** the entire file, destroying any manual additions you made.
*   **Strategies to Manage This:**

    *   **(A) Generate Once, Then Manual Updates:**
        *   **Workflow:** Run the generation command *once* to create the initial `docs/api.md`. After that, **never run the generation command directly on `docs/api.md` again**. Update the file manually whenever you change the API in the code.
        *   **Pros:** Simple workflow, full control over the final document.
        *   **Cons:** Requires discipline. Easy for the documentation to drift out of sync with the actual API if you forget to update it manually. Can be tedious if there are many changes.

    *   **(B) Generate to Temporary File + Manual Merge (Recommended for Now):**
        *   **Workflow:**
            1.  Run the generation command to a *temporary* file (e.g., `docs/api_generated.md` as in the example command above).
            2.  Open both `docs/api.md` (your manually edited version) and `docs/api_generated.md` (the newly generated one).
            3.  Compare them (using a diff tool or just visually).
            4.  Copy any *new* endpoints or significant structural changes from `api_generated.md` into your main `api.md`.
            5.  Update your manual explanations in `api.md` as needed based on the changes.
        *   **Pros:** Prevents accidental loss of your manual additions. Forces you to review API changes during the merge. Keeps docs more likely in sync.
        *   **Cons:** Requires a manual merge step each time you want to update based on code changes.

    *   **(C) Enhance Docstrings + Regenerate Often:**
        *   **Workflow:** Put as much detail as possible (including descriptions, examples using Markdown within the docstring) directly into the Python docstrings for your route functions and Pydantic models. FastAPI's OpenAPI generation includes these descriptions. Regenerate `docs/api.md` (overwriting it) more frequently. Your detailed descriptions from the docstrings will appear in the generated output. You might still need *some* manual additions (like introductory text or overview sections).
        *   **Pros:** Keeps documentation very close to the code. Structural API changes are automatically reflected.
        *   **Cons:** Docstrings can become very large and potentially cluttered. Not all desirable documentation (like high-level explanations or cross-endpoint flows) fits neatly into docstrings. You might lose some manual *formatting* in the main `api.md` file upon regeneration.

**Recommendation for Your Current Stage:**

Start with **Strategy (B) - Generate to Temporary File + Manual Merge.**

1.  Run `fastapi-offline http://127.0.0.1:8000/openapi.json --out docs/api_generated.md`.
2.  Copy the content of `api_generated.md` into a new `docs/api.md`.
3.  Edit `docs/api.md` extensively, adding purpose statements, usage examples, explanations for the WebSocket endpoint and its events.
4.  Commit `docs/api.md`.
5.  *Later*, when you make significant API changes:
    *   Re-run the `fastapi-offline ... --out docs/api_generated.md` command.
    *   Manually compare `api_generated.md` with your existing `docs/api.md` and merge the necessary updates into `docs/api.md`.

This gives you a good balance between leveraging automation and retaining control over the quality and content of your documentation without accidentally losing work. As the project matures, you might lean more towards enhancing docstrings (Strategy C) for simpler updates.