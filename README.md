# ANANA Social

A mobile-first Flet social app built around the existing ANANA Supabase project. It includes authentication flows, profile and privacy screens, feed and explore, post/story composers, story audio playback, conversations, notifications, saved posts, and settings.

## Project layout

- `src/main.py` — Flet entry point
- `src/app.py` — declarative router and app state setup
- `src/theme.py` — ANANA palette and design tokens
- `src/state.py` — observable application state and actions
- `src/services/` — Supabase REST/Auth/Storage, account media, and social operations
- `src/components/` — reusable screen shell, avatars, cards, and state views
- `src/views/` — authentication, home, explore, creation, messaging, profile, and settings screens
- `src/assets/` — app icon and logo-asset note

## Dependencies

Dependencies are declared in `pyproject.toml`: Flet, `httpx2`, `flet-audio`, `flet-video`, and `flet-secure-storage`. The project targets Flet 1.1.4 and Pyodide-compatible async HTTP through `httpx2`.

## Connect the existing Supabase project

1. Open the app and choose **Configure Supabase** (or open Settings → Update project connection).
2. Enter the existing project's HTTPS URL and its public publishable/anon key. Never enter a `service_role` key.
3. Choose **Connect and inspect exposed schema**. The app reads the PostgREST OpenAPI document only; it does not create, alter, reset, or delete database objects.
4. Sign up or sign in. If email confirmation is enabled, confirm the email before signing in.
5. Check the Settings page's exposed-schema list and test operations using accounts permitted by the project's current RLS policies.

The app uses the existing `profiles`, `profile_private`, `posts`, `post_media`, `comments`, `likes`, `follows`, `follow_requests`, `saved_posts`, `conversations`, `conversation_members`, `messages`, `notifications`, `stories`, and `story_views` tables and the existing database functions and storage buckets named in the project brief. Runtime schema inspection is used to filter some insert fields and select known column aliases. It does not replace a review of the actual columns, constraints, storage policies, and RLS behavior in your project.

## Media and story audio

- Avatars use the public `avatars` bucket.
- Post files use the private `posts` bucket and are displayed with signed URLs.
- Story image/video and optional user-selected audio use the private `stories` bucket. Audio is attached to a story and can be played in the story preview/viewer; ANANA does not provide a music library.
- The current client-side upload limit is 20 MB per post/story media or story audio file, 10 MB per avatar, and 15 MB per cover image. Review these limits against your Storage configuration before production use.

## Security and behavior notes

- All client calls use the configured public key and the signed-in access token. Existing RLS and Storage policies remain the access boundary.
- Web sessions are saved through Flet shared preferences; native sessions use `flet-secure-storage`.
- Messages refresh on an 8-second polling interval instead of assuming Realtime is enabled. Notifications and other feeds are refreshed on screen entry or with their refresh action.
- The app never changes Realtime publication settings.
- The official ANANA logo file was not included. `src/assets/logo-asset-needed.md` marks where it should be supplied; the app does not substitute the app icon or a generated wordmark for the official logo.

## Testing status and known gaps

The Python/Flet static checker passes and the app starts in the Flet preview. The welcome screen was visually checked at the available 412×620 preview size. Live authentication, database reads/writes, RLS behavior, signed media access, upload policies, audio playback on a phone, and multi-user Realtime behavior still need to be tested against the actual Supabase project. No project URL/key, schema export, test accounts, or official logo were supplied here, so no live-backend or Android-device test is claimed.

Before production use, verify the actual column names/constraints and policies for every operation, run the feature tests against test accounts, and add coverage for partial upload failures and cleanup. Direct public-post sharing and media attachments in messages are not currently implemented. Selected images preview in the composer; selected video files currently show a file preview card rather than an inline playable preview. Messages use text and polling, not Supabase Realtime subscriptions.
