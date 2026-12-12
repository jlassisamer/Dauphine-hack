# Delivery Standard

## Workflow

Every feature moves through these gates:

1. **Requirements analysis** — define the user need, expected outcome, acceptance criteria, edge cases, and data/integration needs.
2. **Design and UX** — specify layout, design-system usage, navigation, user flow, responsive behaviour, and loading, empty, success, and error states.
3. **Development** — implement frontend and backend logic together. Interactive UI must call real business logic; no placeholder or simulated completion states.
4. **Independent QA** — test the journey as a user, preferably with Playwright/browser automation. Verify API/database effects, validation, navigation, error cases, accessibility, and desktop/tablet/mobile behaviour.
5. **Visual and UX audit** — inspect browser screenshots, identify visual defects and usability friction, then address them.
6. **Fix and retest** — reproduce reported defects, fix them, and rerun the relevant tests. A feature is not released while critical defects remain.

## Non-negotiable rules

- Do not claim an element is complete because it renders. Buttons, links, filters, forms, dropdowns, and search must do their intended work.
- Do not add fake interactions, unconnected UI, or invented integration results.
- Use the backend and persistence layer where the product requires real logic.
- Build accessible, responsive, consistent interfaces for real users.
- Treat loading, empty, error, permission, and success states as part of the feature.
- Developers are not the sole validators of their work. QA evidence must be independent where possible.
- Do not state that a feature works without recording the verification that supports the statement.

## Definition of done

A feature is done only when its requirements, interface, functional logic, integrations, interactions, responsive behaviour, and accessibility have been checked, QA has independently verified it, and no critical bugs remain.

## Handoff report

Every feature handoff must state:

- Implemented functionality.
- Tests performed, including passed and failed checks.
- Browser/screenshot evidence, when browser testing applies.
- Known limitations, remaining bugs, and unverified assumptions.
