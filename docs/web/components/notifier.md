# Notifier (`web/src/components/notifier.tsx`)

Renders nothing. When `state.notice` changes it shows a UiWork toast (message, tone, 5 seconds). Everything that wants to tell the user something calls `controller.notify`.
