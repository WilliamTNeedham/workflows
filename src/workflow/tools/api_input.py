# docs/tools/api_input.md
import json
import time
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter, Retry

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.records import MISSING, dig, records_of, to_frame

GET = "GET"
POST = "POST"
JSON_TYPE = "application/json"
FORM_TYPE = "application/x-www-form-urlencoded"
TEXT_TYPE = "text/plain"
BODY_TYPES: dict[str, str] = {"json": JSON_TYPE, "form": FORM_TYPE, "text": TEXT_TYPE}
BODY_LABELS: dict[str, str] = {
    "auto": "Detect from the text",
    "json": "JSON",
    "form": "Form fields (a=1&b=2)",
    "text": "Plain text",
}
NO_AUTH = "none"
BEARER = "bearer"
BASIC = "basic"
KEY_HEADER = "key_header"
KEY_QUERY = "key_query"
OAUTH = "oauth2"
AUTH_CHOICES: tuple[str, ...] = (NO_AUTH, BEARER, BASIC, KEY_HEADER, KEY_QUERY, OAUTH)
AUTH_LABELS: dict[str, str] = {
    NO_AUTH: "None",
    BEARER: "Bearer token",
    BASIC: "User name and password",
    KEY_HEADER: "API key in a header",
    KEY_QUERY: "API key in the web address",
    OAUTH: "OAuth 2.0 (client credentials)",
}
ONE_PAGE = "none"
NEXT_URL = "next_url"
LINK_HEADER = "link_header"
CURSOR = "cursor"
PAGE_NUMBER = "page"
OFFSET = "offset"
PAGING_CHOICES: tuple[str, ...] = (ONE_PAGE, NEXT_URL, LINK_HEADER, CURSOR, PAGE_NUMBER, OFFSET)
PAGING_LABELS: dict[str, str] = {
    ONE_PAGE: "One request only",
    NEXT_URL: "Address of the next page in the response",
    LINK_HEADER: "Next page in the Link header",
    CURSOR: "Cursor or token from the response",
    PAGE_NUMBER: "Page number",
    OFFSET: "Offset (number of records already read)",
}
BUSY_STATUSES: tuple[int, ...] = (429, 500, 502, 503, 504)
BACKOFF = 0.3
PAIR_COLUMNS: tuple[Setting, ...] = (
    Setting("name", "Name", Kind.TEXT, ""),
    Setting("value", "Value", Kind.TEXT, ""),
)
Pairs = list[tuple[str, str]]


def pairs(rows: object) -> Pairs:
    return [(str(row["name"]).strip(), str(row.get("value", ""))) for row in rows if str(row.get("name", "")).strip()]


def with_param(params: Pairs, name: str, value: str) -> Pairs:
    return [*(pair for pair in params if pair[0] != name), (name, value)]


def request_headers(rows: object, body: str, body_type: str) -> dict[str, str]:
    headers = dict(pairs(rows))
    named = {name.lower() for name in headers}
    if "accept" not in named:
        headers["Accept"] = JSON_TYPE
    declared = BODY_TYPES.get(body_type)
    if declared is None and body.lstrip()[:1] in ("{", "["):
        declared = JSON_TYPE
    if body.strip() and declared is not None and "content-type" not in named:
        headers["Content-Type"] = declared
    return headers


def make_session(retries: int) -> requests.Session:
    session = requests.Session()
    if retries > 0:
        policy = Retry(
            total=retries,
            backoff_factor=BACKOFF,
            status_forcelist=BUSY_STATUSES,
            allowed_methods=None,
            raise_on_status=False,
            respect_retry_after_header=True,
        )
        session.mount("http://", HTTPAdapter(max_retries=policy))
        session.mount("https://", HTTPAdapter(max_retries=policy))
    return session


def send(session: requests.Session, method: str, url: str, **options: object) -> requests.Response:
    try:
        return session.request(method, url, **options)
    except requests.RequestException as error:
        raise EngineError("network_error", url=url, text=str(error)) from error


def fetch(session: requests.Session, method: str, url: str, params: Pairs, body: str, headers: dict[str, str], timeout: int, verify: bool, auth: object) -> tuple[object, requests.Response]:
    response = send(
        session,
        method,
        url,
        params=params or None,
        data=body.encode("utf-8") if body.strip() else None,
        headers=headers,
        timeout=timeout,
        verify=verify,
        auth=auth,
    )
    if response.status_code >= 400:
        raise EngineError("http_error", status=response.status_code, url=url, reason=response.reason or "")
    try:
        return json.loads(response.content), response
    except ValueError as error:
        raise EngineError("bad_json", field=url, text=str(error)) from error


def access_token(session: requests.Session, config: Config, timeout: int, verify: bool) -> str:
    url = ApiInput.require(config, "token_url")
    form = {"grant_type": "client_credentials", "client_id": str(config["client_id"]), "client_secret": str(config["client_secret"])}
    if str(config["scope"]).strip():
        form["scope"] = str(config["scope"]).strip()
    response = send(session, POST, url, data=form, headers={"Accept": JSON_TYPE}, timeout=timeout, verify=verify)
    try:
        document = response.json()
    except ValueError as error:
        raise EngineError("token_failed", url=url, text=str(response.status_code) + " " + (response.reason or "")) from error
    token = document.get("access_token") if isinstance(document, dict) else None
    if response.status_code >= 400 or not isinstance(token, str) or not token:
        detail = document.get("error_description") or document.get("error") if isinstance(document, dict) else None
        raise EngineError("token_failed", url=url, text=str(detail or (str(response.status_code) + " " + (response.reason or ""))))
    return token


def credentials(session: requests.Session, config: Config, headers: dict[str, str], timeout: int, verify: bool) -> tuple[object, Pairs]:
    mode = str(config["auth"])
    named = {name.lower() for name in headers}
    extra: Pairs = []
    auth: object = None
    match mode:
        case "bearer" if "authorization" not in named:
            headers["Authorization"] = "Bearer " + str(config["token"]).strip()
        case "basic":
            auth = (str(config["username"]), str(config["password"]))
        case "key_header":
            headers[ApiInput.require(config, "key_name")] = str(config["key_value"])
        case "key_query":
            extra = [(ApiInput.require(config, "key_name"), str(config["key_value"]))]
        case "oauth2" if "authorization" not in named:
            headers["Authorization"] = "Bearer " + access_token(session, config, timeout, verify)
    return auth, extra


def follow(config: Config, document: object, response: requests.Response, url: str, params: Pairs, extra: Pairs, found: int, taken: int, pages: int) -> tuple[str, Pairs] | None:
    style = str(config["paging"])
    name = str(config["page_param"]).strip()
    match style:
        case "next_url":
            value = dig(document, str(config["next_path"]).strip())
            if isinstance(value, str) and value.strip():
                return urljoin(url, value.strip()), extra
        case "link_header":
            link = response.links.get("next")
            if link and link.get("url"):
                return urljoin(url, link["url"]), extra
        case "cursor":
            value = dig(document, str(config["next_path"]).strip())
            if value is not MISSING and value is not None and value is not False and str(value) != "":
                return url, with_param(params, name, str(value))
        case "page" if found > 0:
            return url, with_param(params, name, str(int(config["page_start"]) + pages))
        case "offset" if found > 0:
            return url, with_param(params, name, str(taken))
    return None


def first_params(config: Config, params: Pairs) -> Pairs:
    style = str(config["paging"])
    if style == PAGE_NUMBER:
        return with_param(params, str(config["page_param"]).strip(), str(int(config["page_start"])))
    if style == OFFSET:
        return with_param(params, str(config["page_param"]).strip(), "0")
    return params


class ApiInput(Tool):
    key = "api_input"
    label = "Web API"
    category = "Input & Output"
    icon = "api_input.svg"
    summary = "Read JSON records from a web address (a REST API), with sign-in and several ways of following pages."
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("url", "URL", Kind.TEXT, ""),
        Setting("method", "Method", Kind.CHOICE, GET, choices=(GET, POST)),
        Setting("params", "Query parameters", Kind.TABLE, columns=PAIR_COLUMNS),
        Setting("headers", "Headers", Kind.TABLE, columns=PAIR_COLUMNS),
        Setting("body_type", "Body type", Kind.CHOICE, "auto", choices=tuple(BODY_LABELS), labels=BODY_LABELS, visible_when=("method", POST)),
        Setting("body", "Request body", Kind.MULTILINE, "", visible_when=("method", POST)),
        Setting("auth", "Sign-in", Kind.CHOICE, NO_AUTH, choices=AUTH_CHOICES, labels=AUTH_LABELS),
        Setting("token", "Token", Kind.TEXT, "", visible_when=("auth", BEARER), secret=True),
        Setting("username", "User name", Kind.TEXT, "", visible_when=("auth", BASIC)),
        Setting("password", "Password", Kind.TEXT, "", visible_when=("auth", BASIC), secret=True),
        Setting("key_name", "Key name (header or parameter)", Kind.TEXT, "X-Api-Key", visible_when=("auth", (KEY_HEADER, KEY_QUERY))),
        Setting("key_value", "Key", Kind.TEXT, "", visible_when=("auth", (KEY_HEADER, KEY_QUERY)), secret=True),
        Setting("token_url", "Token URL", Kind.TEXT, "", visible_when=("auth", OAUTH)),
        Setting("client_id", "Client ID", Kind.TEXT, "", visible_when=("auth", OAUTH)),
        Setting("client_secret", "Client secret", Kind.TEXT, "", visible_when=("auth", OAUTH), secret=True),
        Setting("scope", "Scope (optional)", Kind.TEXT, "", visible_when=("auth", OAUTH)),
        Setting("path", "Records path (empty = the whole response)", Kind.TEXT, ""),
        Setting("paging", "Next pages", Kind.CHOICE, ONE_PAGE, choices=PAGING_CHOICES, labels=PAGING_LABELS),
        Setting("next_path", "Path to the next page in the response", Kind.TEXT, "", visible_when=("paging", (NEXT_URL, CURSOR))),
        Setting("page_param", "Query parameter to set", Kind.TEXT, "page", visible_when=("paging", (CURSOR, PAGE_NUMBER, OFFSET))),
        Setting("page_start", "First page number", Kind.INTEGER, 1, minimum=0, visible_when=("paging", PAGE_NUMBER)),
        Setting("max_pages", "Most pages to read", Kind.INTEGER, 10, minimum=1, visible_when=("paging", (NEXT_URL, LINK_HEADER, CURSOR, PAGE_NUMBER, OFFSET))),
        Setting("pause", "Pause between requests (milliseconds)", Kind.INTEGER, 0, minimum=0, visible_when=("paging", (NEXT_URL, LINK_HEADER, CURSOR, PAGE_NUMBER, OFFSET))),
        Setting("timeout", "Timeout in seconds", Kind.INTEGER, 30, minimum=1),
        Setting("retries", "Retries when the server is busy or unreachable", Kind.INTEGER, 2, minimum=0),
        Setting("verify_ssl", "Check the server's security certificate", Kind.BOOLEAN, True),
    )

    @classmethod
    def configure(cls, config: Config) -> Config:
        resolved = super().configure(config)
        if "paging" not in config and str(config.get("next_path", "")).strip():
            resolved["paging"] = NEXT_URL
        return resolved

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        url = cls.require(config, "url")
        method = str(config["method"])
        body = str(config["body"]) if method == POST else ""
        timeout = max(1, int(config["timeout"]))
        verify = bool(config["verify_ssl"])
        style = str(config["paging"])
        pages = max(1, int(config["max_pages"])) if style != ONE_PAGE else 1
        pause = max(0, int(config["pause"])) / 1000
        path = str(config["path"]).strip()
        if style in (NEXT_URL, CURSOR):
            cls.require(config, "next_path")
        if style in (CURSOR, PAGE_NUMBER, OFFSET):
            cls.require(config, "page_param")
        headers = request_headers(config["headers"], body, str(config["body_type"]))
        first = url
        records: list[object] = []
        with make_session(max(0, int(config["retries"]))) as session:
            auth, extra = credentials(session, config, headers, timeout, verify)
            base = [*pairs(config["params"]), *extra]
            params = first_params(config, base)
            for read in range(1, pages + 1):
                document, response = fetch(session, method, url, params, body, headers, timeout, verify, auth)
                found = dig(document, path)
                if found is MISSING:
                    raise EngineError("missing_path", path=path, url=url)
                page = records_of(found)
                records.extend(page)
                step = follow(config, document, response, url, params, extra, len(page), len(records), read)
                if step is None or read == pages:
                    break
                url, params = step
                if pause:
                    time.sleep(pause)
        return {"out": to_frame(records, first).lazy()}
