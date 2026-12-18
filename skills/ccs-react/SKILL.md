---
name: ccs-react
description: React and Next.js standard - components, hooks, state and data fetching, server components, accessibility, testing. Use when building React UIs.
---

# React and Next.js Standard

Components that are small, accessible, typed and predictable. Also load `ccs-javascript-typescript` for language rules and `ccs-html-css` for markup and styling.

## Toolchain

- TypeScript strict; React 19.2 or later (19.3 is current); Next.js 16 App Router for new full-stack apps, Vite for SPAs.
- Patch promptly: Server Components have had critical advisories (an unauthenticated RCE fixed in React 19.0.1, 19.1.2 and 19.2.1, December 2025) and Next.js ships scheduled monthly security releases. Renovate or Dependabot must raise React and Next.js patch updates as high priority, and a deployment is not done until the patched version is live.
- ESLint with `eslint-plugin-react`, `react-hooks` v7 (`reactHooks.configs.flat.recommended` already includes the React Compiler rules such as `set-state-in-effect` and `purity`; it sets `exhaustive-deps` to `warn`, so override it to `error`, executed), `jsx-a11y`; ESLint 10 flat config only. Compiler v1.0 shipped 2025-10.
- Vitest + Testing Library; Playwright for E2E; Storybook for component development and visual tests where valuable.

## Project structure (feature-based)

```
src/
  app/                 # routes (Next.js) or router setup
  features/
    checkout/
      components/
      hooks/
      api.ts           # data fetching for this feature
      schemas.ts       # zod schemas
      checkout.test.tsx
  components/ui/       # shared, design-system primitives
  lib/                 # framework-agnostic utilities, api client
```

Features do not import from each other's internals; share through `components/ui` or `lib`.

## Components

- Function components only. One exported component per file, named like the file (`OrderSummary.tsx`).
- Props typed with an explicit type; destructure in the signature; avoid passing whole objects when a component needs two fields.
- Keep components small: if it scrolls past one screen or mixes data fetching, state and complex layout, split it (container/presentational or custom hook plus view).
- Composition over configuration: prefer `children` and slots to a dozen boolean props.
- No business logic in JSX; compute values before `return`.
- Lists have stable, unique `key`s from data IDs, never array indexes for dynamic lists.
- Conditional rendering with clear branches; avoid `{count && <X/>}` when `count` can be `0` (renders `0`); use `count > 0 &&`.

## Hooks

- Follow the Rules of Hooks: top level only, only in components or custom hooks.
- Never silence `exhaustive-deps`. If dependencies cause loops, restructure (move functions inside the effect, use functional updates, `useEffectEvent`, stable since React 19.2).
- **You probably do not need an effect**: derive values during render; handle user events in event handlers; use `key` to reset state; fetch with a data library instead of `useEffect` + `useState`.
- Effects that subscribe must clean up (listeners, timers, subscriptions, AbortController for fetches).
- Extract reusable stateful logic into custom hooks named `useXxx`, each with tests.
- `useMemo`/`useCallback` only for measured performance problems, referential stability required by dependencies, or expensive computations. With React Compiler, rely on it instead.

## State management decision guide

| State type | Tool |
| --- | --- |
| Local UI state (open, input value) | `useState`, `useReducer` |
| Derived values | Compute during render |
| Server data (cache, loading, errors, refetch) | TanStack Query, SWR, RTK Query, or Next.js server components and `fetch` caching |
| URL state (filters, pagination, tabs) | Router search params |
| Form state | React Hook Form + Zod resolver, or server actions with `useActionState` |
| Cross-cutting client state (theme, session, cart) | Context for low-frequency updates; Zustand or Redux Toolkit for complex or high-frequency global state |

Never copy server data into global client state stores by hand.

## Next.js (App Router)

- Server Components by default; add `"use client"` only for interactivity, browser APIs or client hooks, as low in the tree as possible.
- Fetch data on the server; pass serializable props to client components. Never send secrets or full records with sensitive fields to the client.
- Proxy (`proxy.ts`) is not an authorization boundary: Next.js stopped treating Proxy bypasses as vulnerabilities in the December 2026 security release. Authorize next to the data, in Server Components, Server Actions, Route Handlers or a data access layer.
- Server Actions and Route Handlers validate input with Zod and **re-check authentication and authorization on every call**; they are public endpoints.
- Mark server-only modules with `import "server-only"`; only `NEXT_PUBLIC_` env vars reach the browser, so never put secrets there.
- Use `loading.tsx`, `error.tsx`, `not-found.tsx` and Suspense boundaries for states.
- Images with `next/image`, fonts with `next/font`, metadata API for SEO.
- Configure security headers (CSP with nonces, HSTS) in `proxy.ts` (named `middleware.ts` before Next.js 16) or `next.config` headers.

## Forms

- Labels associated with inputs; client-side validation for UX, server-side validation for security (same Zod schema).
- Show errors next to fields, linked with `aria-describedby`; summarise errors on submit and move focus to the first error.
- Disable double submission; show pending state; handle server errors.

## Accessibility (WCAG 2.2 AA, mandatory)

- Semantic HTML first (`button`, `a`, `nav`, `main`, `label`, `table`); ARIA only when no native element fits.
- Every interactive element is keyboard reachable and operable with visible focus; no `div onClick` without role, tabIndex and key handlers (prefer `button`).
- Images have meaningful `alt` (or `alt=""` if decorative); icons-only buttons have accessible names.
- Colour contrast at least 4.5:1 for text; do not convey meaning by colour alone.
- Manage focus on route changes, dialogs (trap and restore focus) and dynamic content; use accessible primitives (Radix UI, React Aria, Headless UI) for complex widgets.
- Announce async updates with live regions where appropriate.
- Respect `prefers-reduced-motion`.
- Test with `jsx-a11y`, axe (jest-axe/Playwright), and keyboard plus screen reader passes.

## Performance

- Measure Core Web Vitals (LCP, INP, CLS) with real-user monitoring and Lighthouse CI.
- Code-split routes and heavy components (`React.lazy`, `next/dynamic`).
- Virtualize long lists (TanStack Virtual).
- Avoid unnecessary re-renders: colocate state, split contexts by update frequency, memoize only with profiler evidence.
- Use `useTransition`/`useDeferredValue` for non-urgent updates.
- Optimise images and fonts; avoid layout shift with explicit dimensions.
- Keep bundle size in check (analyse with the bundler's analyzer; set budgets).

## Security

- React escapes by default; `dangerouslySetInnerHTML` requires sanitization with DOMPurify and a review comment.
- Validate URLs before using them in `href`/`src` (block `javascript:`).
- Store session tokens in `HttpOnly` cookies, not `localStorage`.
- Never trust client-side checks for authorization; the server decides.
- Do not log or send personal data to analytics without consent and masking.
- Keep dependencies patched; review third-party scripts; use Subresource Integrity for CDN assets.

## Testing

- Test behaviour from the user's perspective with Testing Library: query by role, label and text (`getByRole("button", { name: /pay/i })`), not by class or test ID unless necessary.
- `userEvent` over `fireEvent`.
- Mock the network with MSW, not fetch internals.
- Test custom hooks with `renderHook`.
- E2E for critical journeys with Playwright, including an axe check.

```tsx
// Setup (vitest `environment: "jsdom"`, `@testing-library/jest-dom/vitest`):
const server = setupServer();   // from "msw/node"
beforeAll(() => server.listen());
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

it("shows an error when the card is declined", async () => {
  server.use(http.post("/api/pay", () => HttpResponse.json({ code: "CARD_DECLINED" }, { status: 402 })));
  render(<Checkout />);
  await userEvent.click(screen.getByRole("button", { name: /pay now/i }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/card was declined/i);
});
```

## Review checklist

- [ ] Components small, typed, composed; no logic-heavy JSX.
- [ ] Hooks rules and exhaustive deps respected; no unnecessary effects.
- [ ] Server data via a data library or server components, not ad hoc effects.
- [ ] Accessible: semantic elements, labels, keyboard, focus, contrast; axe clean.
- [ ] No secrets or sensitive data shipped to the client; server actions re-check auth.
- [ ] Tests query by role; critical flows covered by E2E.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Disabling exhaustive-deps fixes the loop." | It hides stale closures that become bugs. Fix the dependency design. |
| "`useEffect` to sync derived state is fine." | It causes extra renders and bugs. Compute during render. |
| "Accessibility can come later." | Retrofitting is expensive and often legally required. Build it in. |
| "Memoize everything for performance." | Memoization has costs and adds complexity. Profile first. |
