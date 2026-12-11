---
name: browser-testing
description: 'Functionally test web pages, frontend, login, network behavior, E2E scenarios and Mini Apps in a browser. Use for «проверь UI», «проверь авторизацию», «найди ошибку в браузере» or «запусти E2E».'
---

# Browser testing

1. Read project instructions and existing run/test commands. Inspect the test environment and confirm its data, credentials and external integrations are isolated before taking actions. Reuse existing E2E tests where appropriate and authorized.
2. Determine the actual port from configuration, runtime logs or listener inspection. Reuse a healthy local instance only if its identity and isolation are known. If needed and permitted, launch with the project's command, record the task-owned process, and wait for a successful readiness check. Resolve conflicts using a supported alternate port.
3. Use an available browser tool such as Chrome DevTools MCP, Playwright or the agent's browser. Prefer a fresh test context. Follow the requested scenario and assert visible outcomes or test-state changes. For a Mini App, use the supported test host and platform test context.
4. Inspect relevant console errors and network behavior when the tool exposes them. Verify response status and user-visible behavior, and attribute failures to the step that produced them. Keep request bodies, credentials, cookies and tokens out of artifacts and reports. Save screenshots only as needed in approved local storage and redact private data.
5. Close task-owned browser resources and stop only processes started by this task. Leave existing listeners and user Docker containers running.
6. Report the URL or environment, scenarios, observed results, relevant console/network symptoms, artifact paths and any unverified checks.

Use isolated test accounts and synthetic data. Do not bypass CAPTCHA, 2FA or authorization, use production credentials, modify real customer data, or make real payments or orders. Keep application data and screenshots off third-party services. Tool absence is a verification limitation. Choose from available tooling before considering any installation.
