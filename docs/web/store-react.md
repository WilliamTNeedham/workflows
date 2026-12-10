# React bindings (`web/src/store-react.tsx`)

- `ControllerProvider` puts the [`Controller`](controller.md) in context; `useController()` returns it (and throws if there is no provider).
- `useAppState(selector)`: subscribes to the controller's store with `useSyncExternalStore` and returns the selected slice. Select the smallest slice you need; a component re-renders only when its slice changes by reference.
