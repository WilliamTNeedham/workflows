# Web API (`tools/api_input.py`, key `api_input`)

Reads JSON from a web address (a REST API) and turns the records into rows. Output: **Output**. Needs network access when it runs. HTTP is done with the `requests` package, one `Session` per run.

| Setting | Default | Notes |
|---|---|---|
| URL | (none) | Required. `http://` or `https://`. |
| Method | GET | GET or POST. |
| Query parameters | (none) | Name/value rows added to the URL (URL-encoded). Rows with an empty name are skipped; a name may repeat. |
| Headers | (none) | Name/value rows. `Accept: application/json` is added unless you set `Accept`. |
| Body type | Detect from the text | POST only. **JSON**, **Form fields** (`a=1&b=2`) or **Plain text** set `Content-Type` unless a header already does. **Detect** sends JSON when the body starts with `{` or `[`. |
| Request body | (empty) | POST only. Sent as UTF-8. |
| Sign-in | None | **Bearer token** (adds `Authorization: Bearer <Token>` unless you set `Authorization`), **User name and password** (HTTP basic), **API key in a header** or **in the web address** (Key name + Key), **OAuth 2.0 (client credentials)**: posts Client ID, Client secret and the optional Scope to the Token URL, then sends the returned `access_token` as a bearer token. Only the fields of the chosen sign-in are shown. Token, Password, Key and Client secret are typed into hidden password boxes. |
| Records path | (empty) | Dotted path to the records in the response, such as `data.items`; empty = the whole response. A list gives one row per item; an object gives one row. |
| Next pages | One request only | How to read more pages: **Address of the next page in the response** (at *Path to the next page*; a relative address is resolved against the current one), **Next page in the Link header** (`rel="next"`), **Cursor or token from the response** (the value at *Path to the next page* is sent as the *Query parameter to set*), **Page number** (the parameter counts up from *First page number*), **Offset** (the parameter is the number of records read so far, starting at 0). Paging stops when there is no next page, when a page-number or offset page is empty, or at *Most pages to read*. |
| Path to the next page | (empty) | Next-page address and cursor paging. Required for them. |
| Query parameter to set | `page` | Cursor, page number and offset paging. |
| First page number | 1 | Page number paging. |
| Most pages to read | 10 | Every paging style. |
| Pause between requests | 0 ms | Every paging style: waits this long before each next page. |
| Timeout in seconds | 30 | Per request. |
| Retries when the server is busy or unreachable | 2 | Retries on connection errors and on 429, 500, 502, 503 and 504, with a growing wait (0.3 s base) that respects `Retry-After`. |
| Check the server's security certificate | on | Off accepts self-signed certificates. |

Workflows saved before **Next pages** existed that set *Path to the next page* load as **Address of the next page in the response** (`configure`), so they keep paging.

The records of every page are stacked into one table, the structure inferred from all of them. Nested objects stay record fields and arrays stay list fields: use [Expand Record](unnest.md) and [Expand List](explode.md) to go further, or the `Field`, `JsonGet` and `List…` functions in a [Formula](formula.md).

## Errors

| Code | When |
|---|---|
| `missing_setting` | no URL |
| `network_error` | the server could not be reached, the connection broke, the address is invalid or the timeout passed (`url`, `text`) |
| `http_error` | the server answered 400 or above (`status`, `url`, `reason`) |
| `bad_json` | the response is not valid JSON, or the records can't be combined into one table (`field` holds the URL, `text` the reason) |
| `missing_path` | nothing exists at the records path (`path`, `url`) |
| `token_failed` | OAuth 2.0: the token URL refused the client or returned no `access_token` (`url`, `text`) |

## Caching

The tool has no fingerprint of its own: its [cache](../engine/cache.md) key is its settings plus its inputs. A run or preview with the same settings reuses the data already fetched and doesn't call the server again. Change any setting, or use **Clear cached results** in the designer, to fetch again. A failed request is never cached.

Secrets such as tokens are stored in the workflow file with the other settings.
