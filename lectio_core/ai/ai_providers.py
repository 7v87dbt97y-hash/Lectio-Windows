"""Claude Code and Gemini (Google Antigravity CLI) as AI providers next to Codex.

The provider follows from the chosen model: Claude models are "claude-…", Gemini models
are "gemini-…", every other model id is a Codex model. So the existing model choice (global default, per-module
override, "Brug standard", model_used on receipts) also chooses the provider.

Claude runs as an ephemeral, restricted `claude -p` turn: no saved session, no user
settings or MCP servers, no commands or file writes, structured JSON output. Attached
images are files in the turn's own folder that it may read; web search only when allowed.
"""
import glob
import json
import os
import re
import subprocess
import threading
from pathlib import Path

from lectio_core.ai.executables import installed_program

CLAUDE_PROVIDER = 'claude'
CODEX_PROVIDER = 'codex'
GEMINI_PROVIDER = 'gemini'

CLAUDE_DEFAULT_MODEL = 'claude-opus-5-5'
CLAUDE_EFFORTS = (
    ('low', 'Hurtigst, til enkle opgaver'),
    ('medium', 'God balance mellem tid og grundighed'),
    ('high', 'Grundigere ræsonnement'),
    ('xhigh', 'Meget grundigt'),
    ('max', 'Mest grundigt, langsomst'),
)
CLAUDE_MODELS = (
    (CLAUDE_DEFAULT_MODEL, 'Claude Opus 5.5', 'Anthropics mest kapable model til krævende opgaver'),
    ('claude-sonnet-5-5', 'Claude Sonnet 5.5', 'Hurtig og stærk til de fleste opgaver'),
    ('claude-haiku-5-5', 'Claude Haiku 5.5', 'Hurtigst, til korte svar'),
    ('claude-fable-5-1', 'Claude Fable 5.1', 'Anthropics model til lange, sammenhængende tekster'),
)

_USAGE_LIMIT = ('usage limit', 'rate limit', 'quota', 'overloaded', 'credit balance')
# Claude Code's subscription limits: "You've hit your 5-hour limit · resets 11:10am", "You've hit your weekly limit".
# On 10.12.2026 they came back as API status 429 and were told as a lost connection, 167 times.
_CLAUDE_PLAN_LIMIT = re.compile(r"hit your [\w -]{0,30}limit|(?:5-hour|weekly|opus|session) limit (?:reached|·|resets)")


def provider_for_model(model):
    """The provider that serves this model id."""
    model = str(model or '')
    if model.startswith('claude-'):return CLAUDE_PROVIDER
    if model.startswith('gemini-'):return GEMINI_PROVIDER
    return CODEX_PROVIDER


def claude_models():
    """Claude Code's models in the app's catalog shape (same as discovered Codex models): its own list once it has
    answered (claude_catalog), else the fixed one above."""
    from lectio_core.ai import claude_catalog
    listed = claude_catalog.models()
    if listed:return listed
    efforts = [dict(reasoningEffort=effort, description=text) for effort, text in CLAUDE_EFFORTS]
    return [dict(model=model, displayName=name, description=text, isDefault=model == CLAUDE_DEFAULT_MODEL,
                 inputModalities=['text', 'image'], supportedReasoningEfforts=efforts,
                 defaultReasoningEffort='medium', provider=CLAUDE_PROVIDER)
            for model, name, text in CLAUDE_MODELS]


# Where the AI CLIs' installers put them, looked at before PATH (installed_program); constants so tests can move them.
SYSTEM_BIN = ('/opt/homebrew/bin', '/usr/local/bin')
APPLICATIONS = '/Applications'


def claude_executable(home=None):
    """The Claude Code CLI: installed locally or with Homebrew, bundled with the Claude desktop app, else on PATH."""
    home = Path(home or Path.home())

    def version(path):
        parts = Path(path).parts
        index = parts.index('claude-code') + 1 if 'claude-code' in parts else -1
        return tuple(int(n) if n.isdigit() else 0 for n in parts[index].split('.')) if index > 0 else ()

    def fixed():
        bundled = glob.glob(str(home / 'Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude'))
        return [str(home / '.local/bin/claude'), str(home / '.claude/local/claude'), *(os.path.join(folder, 'claude') for folder in SYSTEM_BIN),
                *sorted(bundled, key=version, reverse=True)]
    return installed_program(('claude', str(home)), 'claude', fixed)


def claude_environment():
    """No API keys from the environment: Claude Code uses the user's own Claude login."""
    env = dict(os.environ)
    for key in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'CLAUDE_CODE_OAUTH_TOKEN', 'OPENAI_API_KEY', 'CODEX_API_KEY'):
        env.pop(key, None)
    return env


def claude_login_saved(home=None):
    """Whether Claude Code has a saved login, without starting Claude Code or reading the secret.

    Starting Claude Code makes macOS ask for Accessibility on Lectio's behalf (Claude Code
    probes it for its own computer-use features), so routine checks must not launch it.
    """
    if (Path(home or Path.home()) / '.claude/.credentials.json').is_file():return True
    try:
        # Only the entry's existence; without -w no password is read or shown.
        return subprocess.run(['/usr/bin/security', 'find-generic-password', '-s', 'Claude Code-credentials'],
                              capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def claude_login_stamp(home=None):
    """Which saved Claude login there is now (when it was last written), or None. As above: never the secret itself."""
    try:
        info = (Path(home or Path.home()) / '.claude/.credentials.json').stat()
        return 'file', info.st_mtime_ns
    except OSError:pass
    try:
        done = subprocess.run(['/usr/bin/security', 'find-generic-password', '-s', 'Claude Code-credentials'],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    written = re.search(r'"mdat"<timedate>=(\S+)', done.stdout)
    return ('keychain', written[1]) if done.returncode == 0 and written else None


def claude_logged_in(executable, cwd=None):
    """True when Claude Code has a subscription login (`claude auth status --json`)."""
    try:
        done = subprocess.run([executable, 'auth', 'status', '--json'], capture_output=True, text=True,
                              timeout=15, cwd=cwd, env=claude_environment())
        return done.returncode == 0 and bool(json.loads(done.stdout or '{}').get('loggedIn'))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def claude_agent_settings(folder, readable=()):
    """The sandbox Claude Code puts around the file agent's commands (Seatbelt on macOS), as Codex' workspace-write
    and Antigravity's terminal sandbox do for theirs.

    A command writes only in the work folder (and the temporary folder), reaches no network, and reads nothing in
    the home folder but the work folder and the folders in readable (the Python it is told to use, attached
    pictures). The file tools are kept to the working folders as well. Without it, a hidden instruction in a
    teacher's file could make the agent run any command with the student's own rights. A sandbox that cannot
    start ends the turn (failIfUnavailable): it never runs without one, and no command may ask to leave it."""
    folders = list(dict.fromkeys(str(Path(path).resolve()) for path in (folder, *readable) if path))
    return {
        'sandbox': {'enabled': True, 'failIfUnavailable': True, 'allowUnsandboxedCommands': False,
                    'autoAllowBashIfSandboxed': True,
                    'network': {'allowedDomains': [], 'strictAllowlist': True},
                    'filesystem': {'denyRead': ['~/'], 'allowRead': folders}},
        'permissions': {'blockReadsOutsideWorkingDirectories': True, 'blockWritesOutsideWorkingDirectories': True},
    }


def claude_command(executable, schema, *, model, effort=None, read_files=False, web=False, agent=False, stream=False,
                   folder=None, readable=(), fast=False):
    """An ephemeral `claude -p` turn that returns JSON matching schema.

    agent: the file agent may read, edit and run tools inside its own work folder (folder, required), in Claude
    Code's sandbox (claude_agent_settings), like Codex' workspace-write sandbox. Otherwise the turn is restricted
    (no commands, no writes) and may only read its folder (attached images) and search the web.
    stream: the turn prints what it writes while it writes it (ClaudeStream reads it), for a chat
    that shows the answer as it comes. The same turn and the same final result otherwise.
    fast: Hurtig tilstand, Claude Code's paid fast mode (lectio_core.ai.speed). It goes into the turn's one
    --settings value, next to the file agent's sandbox, never as a second one.
    """
    command = [executable, '-p', '--output-format', 'stream-json' if stream else 'json', '--json-schema', json.dumps(schema, ensure_ascii=False),
               '--model', model, '--no-session-persistence', '--strict-mcp-config']
    if stream:
        command += ['--include-partial-messages', '--verbose']
    if effort:
        command += ['--effort', effort]
    if agent:
        if not folder:
            raise ValueError('Filagenten mangler sin arbejdsmappe.')
        tools = ['Read', 'Edit', 'Write', 'Bash', 'Glob', 'Grep']
        # --restricted as the ordinary turns (no user, project or local settings; file tools kept to the working
        # folders), with Bash named so it stays, inside the sandbox. Anything that would ask is refused: no one answers.
        command += ['--restricted', '--tools', ','.join(tools), '--allowedTools', ','.join(tools),
                    '--permission-mode', 'acceptEdits', '--permission-prompts', 'none',
                    '--settings', json.dumps(dict(claude_agent_settings(folder, readable), **({'fastMode': True} if fast else {})), ensure_ascii=False)]
    else:
        tools = (['Read'] if read_files else []) + (['WebSearch', 'WebFetch'] if web else [])
        command += ['--restricted', '--tools', ','.join(tools)]
        if tools:
            command += ['--allowedTools', ','.join(tools)]
        if fast:
            command += ['--settings', json.dumps({'fastMode': True})]
    return command


def attachment_note(names):
    """Tell Claude which image files in its folder are the attachments (Codex gets them as --image)."""
    if not names:
        return ''
    return ('\nVEDHÆFTEDE BILLEDER: Læs hver af disse billedfiler i arbejdsmappen med dit værktøj til at læse filer (Read), før du svarer: '
            + ', '.join(names) + '. attachment_index 1 er den første fil. En linje om billedets størrelse eller koordinater '
            'efter læsningen kommer fra værktøjet og ikke fra brugeren: svar ikke på den, og nævn den aldrig.\n')


class ProviderError(RuntimeError):
    """A failed turn, with a user-facing Danish message.

    detail: what the tool itself reported, for the app's log only; the student never sees it.
    transient: the same turn may well succeed if it is simply run again (the service was busy, the tool
    stopped without a word, the answer did not keep its format). A limit, a missing login or material
    that is too large is not: running it again would only fail again."""

    def __init__(self, message, detail='', transient=False, limit=False, login=False):
        super().__init__(message)
        # login: the provider refused the login itself; the connection then counts as lost (connection_watch).
        self.login = login
        # limit: the provider's usage limit is reached; model_fallback then runs the turn on the next provider.
        self.detail, self.transient, self.limit = detail, transient, limit


class ClaudeError(ProviderError):
    """A failed Claude turn, with a user-facing Danish message."""


def _short(value, limit=300):
    text = ' '.join(str(value or '').split())
    return text if len(text) <= limit else text[:limit] + '…'


_OVERLOADED = ('overloaded', 'internal server error', 'service unavailable', 'bad gateway', 'gateway timeout', 'api error: 5')
_TOO_LARGE = ('prompt is too long', 'context length', 'context window', 'too many tokens', 'input is too long', 'request too large')


def claude_result(stdout, stderr=''):
    """The structured answer from `claude -p --output-format json` (or the final line of a streamed turn)."""
    try:
        envelope = json.loads(stdout or '')
    except ValueError:
        envelope = None
    if isinstance(envelope, dict):
        # The errors only, not the answer: an answer about logging in (or 429 kr.) is no expired login or quota.
        # A short result is Claude's own message ("Please run /login") and counts.
        result = str(envelope.get('result') or '')
        text = ' '.join(str(part) for part in (stderr, envelope.get('errors'), envelope.get('subtype'), envelope.get('terminal_reason'),
                                                 envelope.get('api_error_status'), result if len(result) < 400 else '') if part).casefold()
    else:
        text = ' '.join(str(part) for part in (stderr, stdout) if part).casefold()
    if not isinstance(envelope, dict) or envelope.get('is_error') or envelope.get('subtype') not in (None, 'success'):
        known = envelope if isinstance(envelope, dict) else {}
        status = known.get('api_error_status')
        detail = ' | '.join(part for part in (
            'subtype ' + str(known['subtype']) if known.get('subtype') else '', 'API-status ' + str(status) if status else '',
            'afsluttet: ' + str(known['terminal_reason']) if known.get('terminal_reason') else '',
            'svar: ' + _short(known.get('result')) if known.get('result') else '',
            'fejl: ' + _short(known.get('errors')) if known.get('errors') else '',
            'stderr: ' + _short(str(stderr)[-600:]) if str(stderr or '').strip() else '',
            '' if known else 'output: ' + (_short(stdout) or 'intet')) if part) or 'ingen oplysninger fra Claude'
        if status == 429 or _CLAUDE_PLAN_LIMIT.search(text) or any(marker in text for marker in _USAGE_LIMIT if marker != 'overloaded'):
            raise ClaudeError('Dit Claude-forbrug er midlertidigt begrænset. Prøv igen senere, eller vælg en Codex-model.', detail, limit=True)
        if 'login' in text or 'authenticat' in text or 'not logged in' in text:
            raise ClaudeError('Claude-login mangler eller er udløbet. Tryk Forbind Claude under Forbindelser.', detail, login=True)
        if any(marker in text for marker in _TOO_LARGE):
            raise ClaudeError('Materialet fylder for meget til Claude i ét svar. Vælg en anden model, eller afgræns opgaven.', detail)
        if 'failifunavailable' in text or 'without a working sandbox' in text:
            # The file agent never runs without its sandbox (claude_agent_settings); trying again would only fail again.
            raise ClaudeError('Claude kunne ikke starte sin sikre arbejdsmappe på denne Mac, så intet er rettet. Vælg en Codex-model til filrettelser.', detail)
        if (isinstance(status, int) and status >= 500) or any(marker in text for marker in _OVERLOADED):
            raise ClaudeError('Claude er overbelastet lige nu og kunne ikke levere et svar. Prøv igen om lidt.', detail, transient=True)
        if known.get('subtype') == 'error_max_structured_output_retries':
            raise ClaudeError('Claude kunne ikke levere et svar i det aftalte format. Prøv igen.', detail, transient=True)
        # Nothing readable came back at all: the tool stopped by itself. Anything else Claude reported is kept in the log.
        raise ClaudeError('Claude kunne ikke levere et svar. Kontrollér Claude-forbindelsen under Forbindelser.', detail, transient=not known)
    value = envelope.get('structured_output')
    if value is None:
        try:
            value = json.loads(envelope.get('result') or '')
        except ValueError:
            value = None
    if not isinstance(value, dict):
        raise ClaudeError('Claude returnerede ikke et svar i det aftalte format.', 'svar: ' + _short(envelope.get('result')), transient=True)
    return value


class ClaudeStream:
    """Follows a streamed Claude turn (`claude_command(..., stream=True)`) line by line.

    Claude writes its structured output as the input of a tool call named StructuredOutput, a piece of JSON at a
    time. text is the "answer" string of that JSON as far as it has come; result is the turn's final line, the same
    envelope the unstreamed turn prints, and the only line claude_result is given (a healthy stream's own lines
    name logins and limits too)."""

    def __init__(self):
        from lectio_core.ai.chat_stream import AnswerPrefix
        self._new_parser = AnswerPrefix
        self._parser = None
        self.text = ''
        self.result = None
        self._again = False

    def feed(self, line):
        """One line of the turn's output. Returns the answer so far when this line changed it, else None."""
        try:
            event = json.loads(line)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None
        if event.get('type') == 'result':
            self.result = event
            return None
        if event.get('type') != 'stream_event' or event.get('parent_tool_use_id'):
            return None
        inner = event.get('event') or {}
        if inner.get('type') == 'content_block_start':
            block = inner.get('content_block') or {}
            # An output Claude has to write again (it did not keep the schema) starts from nothing, but what is shown stands
            # until the new one has come as far: the student never sees the answer taken away and written again.
            self._again = bool(self.text)
            self._parser = self._new_parser() if block.get('type') == 'tool_use' and block.get('name') == 'StructuredOutput' else None
        elif inner.get('type') == 'content_block_delta' and self._parser is not None:
            delta = inner.get('delta') or {}
            if delta.get('type') == 'input_json_delta':
                try:
                    text = self._parser.append(str(delta.get('partial_json') or ''))
                except ValueError:
                    self._parser = None
                    return None
                if text and text != self.text and (len(text) >= len(self.text) or not self._again):
                    self.text = text
                    return text
        return None


# Gemini through Google's Antigravity CLI (`agy`), signed in with the user's own Google account.
#
# Antigravity names one model per thinking level ("gemini-3.8-flash-high"). The app shows them
# as one model ("gemini-3.8-flash") with those levels, like Codex and Claude, and asks for the
# matching variant when a turn runs. A headless `agy -p` turn may read its own work folder;
# writes and commands are denied unless the turn is the file agent, and pages are never fetched
# unless web is allowed.

GEMINI_EFFORT_NAMES = ('minimal', 'low', 'medium', 'high', 'xhigh', 'max')
GEMINI_EFFORT_TEXT = {'minimal': 'Hurtigst', 'low': 'Hurtig, til enkle opgaver', 'medium': 'God balance mellem tid og grundighed',
                      'high': 'Grundigere ræsonnement', 'xhigh': 'Meget grundigt', 'max': 'Mest grundigt, langsomst'}
_GEMINI_VARIANTS = {}
_GEMINI_LOCK = threading.Lock()
_GEMINI_LOGIN_MISSING = ('not logged in', 'not logged into', 'log in with google', 'unauthenticated', 'invalid_grant', 'login required', 'please sign in',
                         'authentication required')
_GEMINI_SIGNED_IN = None  # what Antigravity's last model list said: True, False, or None when it gave no answer
_GEMINI_LIMIT = ('quota', 'rate limit', 'resource_exhausted', 'resource exhausted', '429', 'usage limit', 'too many requests')


def gemini_executable(home=None):
    """The Antigravity CLI: where its installer puts it, else on PATH."""
    home = Path(home or Path.home())
    return installed_program(('agy', str(home)), 'agy',
                             lambda: [str(home / '.local/bin/agy'), *(os.path.join(folder, 'agy') for folder in SYSTEM_BIN)])


def codex_executable():
    """Codex: inside the ChatGPT or Codex app or installed with Homebrew, else on PATH. The fixed places also find it
    when the app is started from Finder, without the terminal's PATH."""
    return installed_program(('codex',), 'codex', lambda: [
        os.path.join(APPLICATIONS, 'ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex'),
        os.path.join(APPLICATIONS, 'Codex.app/Contents/Resources/codex'), *(os.path.join(folder, 'codex') for folder in SYSTEM_BIN)])


def gemini_environment():
    """No API keys or cloud credentials from the environment: Antigravity uses the user's Google login."""
    env = dict(os.environ)
    for key in ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GOOGLE_GENAI_API_KEY', 'GOOGLE_APPLICATION_CREDENTIALS', 'AGY_ADC_AUTH',
                'GOOGLE_CLOUD_PROJECT', 'ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY'):
        env.pop(key, None)
    return env


def parse_gemini_models(text):
    """`agy models` lines ("id<TAB>name") as the app's catalog, one entry per model with its thinking levels.

    Only Gemini models: Antigravity also lists other companies' models, which the app reaches
    through their own providers.
    """
    groups = {}
    for line in str(text or '').splitlines():
        ident, _, name = line.strip().partition('\t')
        ident = ident.strip()
        if not re.fullmatch(r'gemini-[a-z0-9.-]{1,100}', ident):continue
        match = re.fullmatch(r'(gemini-[a-z0-9.-]+?)-(' + '|'.join(GEMINI_EFFORT_NAMES) + r')', ident)
        base, effort = (match[1], match[2]) if match else (ident, None)
        name = re.sub(r'\s*\((?:' + '|'.join(GEMINI_EFFORT_NAMES) + r')\)\s*$', '', name.strip(), flags=re.I) or base
        entry = groups.setdefault(base, dict(name=name, efforts=[]))
        if effort and effort not in entry['efforts']:entry['efforts'].append(effort)
    models = []
    for base, entry in groups.items():
        efforts = sorted(entry['efforts'], key=GEMINI_EFFORT_NAMES.index)
        default = 'medium' if 'medium' in efforts else efforts[0] if efforts else None
        models.append(dict(model=base, displayName=entry['name'], description='Googles Gemini via din Google-konto',
                           inputModalities=['text', 'image'], provider=GEMINI_PROVIDER, defaultReasoningEffort=default,
                           supportedReasoningEfforts=[dict(reasoningEffort=e, description=GEMINI_EFFORT_TEXT[e]) for e in efforts]))
    # The strongest model first: "pro" before "flash", a newer version before an older one.
    def rank(item):
        version = tuple(int(n) for n in re.findall(r'\d+', item['model'].split('-')[1])) if '-' in item['model'] else ()
        # Three places: (-3,) sorted before (-3, -5), so gemini-3-pro came before gemini-3.5-pro.
        version = (version + (0, 0, 0))[:3]
        return ('pro' not in item['model'], tuple(-n for n in version), item['model'])
    models.sort(key=rank)
    if models:models[0]['isDefault'] = True
    return models


def gemini_models(executable, cwd=None, timeout=30):
    """Gemini models on this Google account; [] when Antigravity is missing or not signed in."""
    global _GEMINI_SIGNED_IN
    if not executable:return []
    try:
        done = subprocess.run([executable, 'models'], capture_output=True, text=True, timeout=timeout,
                              cwd=cwd, env=gemini_environment(), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        with _GEMINI_LOCK:_GEMINI_SIGNED_IN = None
        return []
    models = parse_gemini_models(done.stdout) if done.returncode == 0 else []
    said = (str(done.stdout or '') + ' ' + str(done.stderr or '')).casefold()
    with _GEMINI_LOCK:
        # No internet gives no list either: only Antigravity's own words mean that nobody is signed in.
        _GEMINI_SIGNED_IN = True if models else False if any(marker in said for marker in _GEMINI_LOGIN_MISSING) else None
        if models:
            _GEMINI_VARIANTS.clear()
            _GEMINI_VARIANTS.update({m['model']: [e['reasoningEffort'] for e in m['supportedReasoningEfforts']] for m in models})
    return models


def gemini_signed_in():
    """Whether the last model list came from a signed-in Google account; None when it could not be told."""
    with _GEMINI_LOCK:return _GEMINI_SIGNED_IN


def gemini_logged_in(executable, cwd=None):
    """True when Antigravity is signed in with Google: it can list this account's Gemini models."""
    return bool(gemini_models(executable, cwd=cwd))


def gemini_default_model():
    """The strongest Gemini model last seen on the account, for falling back to Gemini."""
    with _GEMINI_LOCK:
        models = list(_GEMINI_VARIANTS)
    return models[0] if models else None


def gemini_quick_model(preferred, chosen=None):
    """A quick Gemini model this account has, for short answers (word help, translations).

    Google renames its models: the fixed quick id ("gemini-3.8-flash") is gone when the account only lists
    Gemini 4 Hydrogen, and every turn on it fails before the app falls back. The account's newest Flash or Lite
    model then answers, else the student's own Gemini model (chosen), else the strongest one. Before the
    account's models are known (nothing listed yet), the fixed id is tried as before.
    """
    with _GEMINI_LOCK:
        known = list(_GEMINI_VARIANTS)  # Strongest first, as parse_gemini_models sorts them.
    if not known or preferred in known:return preferred
    quick = [model for model in known if re.search(r'-(?:flash|lite)(?:-|$)', model)]
    if quick:return quick[0]
    return chosen if chosen in known else known[0]


def gemini_model_argument(model, effort=None, executable=None):
    """Antigravity's own model id for the app's model and thinking level ("gemini-3.8-flash" + "high")."""
    with _GEMINI_LOCK:
        known = dict(_GEMINI_VARIANTS)
    if model not in known and executable:
        gemini_models(executable)
        with _GEMINI_LOCK:
            known = dict(_GEMINI_VARIANTS)
    efforts = known.get(model)
    if not efforts:return model  # A model without levels, or a full Antigravity id.
    if effort not in efforts:effort = 'medium' if 'medium' in efforts else efforts[0]
    return model + '-' + effort


def gemini_command(executable, schema, *, model, web=False, agent=False, stream=False):
    """A headless `agy -p` turn that returns JSON matching schema.

    agent: the file agent may edit and run commands inside its own folder, in Antigravity's
    terminal sandbox. Otherwise the turn may only read its folder (attached images).
    Reading web pages is denied unless web is allowed; nothing reaches MCP servers.
    stream: Antigravity holds a schema-bound answer back until it is finished, so a chat that shows the
    answer as it comes runs without the schema flag; the format is then asked for in the prompt
    (gemini_format_note) and checked by the app (GeminiStream.value).
    """
    deny = ['mcp(*)'] + ([] if web else ['read_url(*)', 'execute_url(*)'])
    permissions = dict(deny=deny + ([] if agent else ['command(*)', 'write_file(*)']))
    if agent:permissions['allow'] = ['command(*)']
    # The prompt arrives on stdin (gemini_input): app contexts are too large for a command-line argument.
    command = [executable, '-p=', '--input-format', 'stream-json', '--output-format', 'stream-json',
               *([] if stream else ['--json-schema', json.dumps(schema, ensure_ascii=False)]),
               '--model', model, '--disable-slash-commands', '--settings', json.dumps(dict(permissions=permissions))]
    if agent:command += ['--mode', 'accept-edits', '--sandbox']
    return command


def gemini_prompt_note(web=False, agent=False):
    """What the turn may use; a denied tool otherwise ends the turn without an answer."""
    if agent:return '\nARBEJDSMÅDE: Du arbejder kun i den aktuelle arbejdsmappe. Hent ingen websider.\n'
    return ('\nARBEJDSMÅDE: Brug ingen terminalkommandoer og skriv ingen filer. Du må kun læse filer i arbejdsmappen.'
            + (' Du må søge på nettet.' if web else ' Brug ikke nettet.') + ' Returnér dit svar direkte i det aftalte JSON-format.\n')


def gemini_input(prompt):
    """The prompt as Antigravity's one stream-json user message on stdin."""
    return json.dumps(dict(event='user', message=dict(role='user', content=prompt)), ensure_ascii=False) + '\n'


def _gemini_envelope(stdout):
    """The run's result: the last "result" event of stream-json output, or a plain json result."""
    found = None
    for line in str(stdout or '').splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('event') == 'result' and isinstance(value.get('result'), dict):found = value['result']
        elif isinstance(value, dict) and 'status' in value and 'event' not in value:found = value
    return found


class GeminiError(ProviderError):
    """A failed Gemini turn, with a user-facing Danish message."""


def gemini_format_note(schema):
    """The answer format in words, for a streamed turn that has no schema flag to hold it."""
    return ('\nSVARFORMAT: Svar med ét JSON-objekt og intet andet: ingen kodeblok, ingen tekst før eller efter. '
            'En backslash i en tekst (fx i LaTeX) skrives som to: \\\\frac, \\\\theta. '
            'Objektet skal følge dette skema: ' + json.dumps(schema, ensure_ascii=False) + '\n')


def _json_object(text):
    """The JSON object a model wrote, also inside a code fence or with a stray word around it; None when there is none."""
    text = str(text or '').strip()
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text).strip()
    for candidate in (text, text[text.find('{'):text.rfind('}') + 1] if '{' in text and '}' in text else ''):
        try:
            value = json.loads(candidate) if candidate else None
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    return None


# A model that writes its JSON by hand may write LaTeX with one backslash. Most commands are then no JSON at all
# (\alpha, \sqrt), but those that begin with b, f, n, r or t are: "\frac" reads as a form feed and "rac", "\theta"
# as a tab and "heta". Such an answer is valid JSON and silently wrong, so it counts as a missed format.
_LATEX_AS_ESCAPE = re.compile(r'(?<!\\)(?:\\\\)*\\(?:b(?:eta|ar|egin|inom|oldsymbol|oxed|ullet|ig)|f(?:rac|orall)|n(?:eq|abla|ot|otin|leq|geq)'
                              r'|r(?:ho|ight|ightarrow|angle)|t(?:heta|imes|ext|extbf|extit|au|an|anh|frac|o|riangle|ilde|herefore))(?![A-Za-z])')
_STRAY_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]|\r(?!\n)')


def _misread_escapes(raw, value):
    """True when the object's texts hold what can only be a misread backslash."""
    def texts(item):
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            for inner in item.values():
                yield from texts(inner)
        elif isinstance(item, list):
            for inner in item:
                yield from texts(inner)
    return bool(_LATEX_AS_ESCAPE.search(raw)) or any(_STRAY_CONTROL.search(text) for text in texts(value))


class GeminiStream:
    """Follows a streamed Gemini turn (`gemini_command(..., stream=True)`) line by line.

    The answer arrives as pieces of the JSON object the prompt asked for. text is its "answer" string as far as it
    has come; value(schema) is the finished object once it has the schema's keys, else None (the caller then
    runs the turn once more with the schema flag, which cannot miss the format)."""

    def __init__(self):
        from lectio_core.ai.chat_stream import AnswerPrefix
        self._parser = AnswerPrefix()
        self._started = False
        self.raw = ''
        self.text = ''
        self.output = ''

    def feed(self, line):
        """One line of the turn's output. Returns the answer so far when this line changed it, else None."""
        self.output += line if line.endswith('\n') else line + '\n'
        try:
            event = json.loads(line)
        except ValueError:
            return None
        step = event.get('step_update') if isinstance(event, dict) else None
        if not isinstance(step, dict) or step.get('step_type') != 'agent_response' or not isinstance(step.get('text_delta'), str):
            return None
        piece = step['text_delta']
        self.raw += piece
        if self._parser is None:
            return None
        if not self._started:
            # A code fence in front of the object is skipped; anything else before "{" means no live text.
            # A fence can arrive in pieces ("`", then "``json"): the start waits until it is complete. It may be "```JSON".
            if re.fullmatch(r'\s*(?:`{1,3}(?:j(?:s(?:on?)?)?)?)?\s*', self.raw, re.I):
                return None
            head = re.sub(r'^\s*(?:```(?:json)?\s*)?', '', self.raw, flags=re.I)
            if not head:
                return None
            self._started = True
            piece = head
        try:
            text = self._parser.append(piece)
        except ValueError:
            self._parser = None
            return None
        if text and text != self.text:
            self.text = text
            return text
        return None

    def value(self, schema):
        found = _json_object(self.raw)
        required = (schema or {}).get('required') or []
        allowed = set((schema or {}).get('properties') or found or {})
        if found is None or any(key not in found for key in required) or not set(found) <= allowed or _misread_escapes(self.raw, found):
            return None
        return found


def gemini_result(stdout, stderr=''):
    """The structured answer from `agy -p --output-format json`."""
    envelope = _gemini_envelope(stdout)
    # Only the error and the result count: the stream's tool output may quote any text.
    response = str((envelope or {}).get('response') or '')
    # The answer counts only when it is short (then it is a message, not an answer that may mention 429 kr.).
    text = ' '.join(str(part) for part in (stderr, (envelope or {}).get('error'), response if len(response) < 400 else '',
                                             stdout if envelope is None else '') if part).casefold()
    ok = isinstance(envelope, dict) and str(envelope.get('status') or '').upper() == 'SUCCESS' and not envelope.get('finished_reason')
    if not ok:
        known = envelope if isinstance(envelope, dict) else {}
        detail = ' | '.join(part for part in (
            'status ' + str(known['status']) if known.get('status') else '', 'afsluttet: ' + str(known['finished_reason']) if known.get('finished_reason') else '',
            'fejl: ' + _short(known.get('error')) if known.get('error') else '', 'svar: ' + _short(known.get('response')) if known.get('response') else '',
            'stderr: ' + _short(str(stderr)[-600:]) if str(stderr or '').strip() else '',
            '' if known else 'output: ' + (_short(stdout) or 'intet')) if part) or 'ingen oplysninger fra Gemini'
        if any(marker in text for marker in _GEMINI_LOGIN_MISSING):
            raise GeminiError('Gemini-login mangler eller er udløbet. Tryk Forbind Gemini under Forbindelser.', detail, login=True)
        if any(re.search(r'\b' + re.escape(marker) + r'\b', text) for marker in _GEMINI_LIMIT):
            raise GeminiError('Dit Gemini-forbrug er midlertidigt begrænset. Prøv igen senere, eller vælg en anden model.', detail, limit=True)
        unavailable = any(marker in text for marker in ('unavailable', 'internal error', 'deadline exceeded')) or bool(re.search(r'\b50[0234]\b', text))
        raise GeminiError('Gemini kunne ikke levere et svar. Kontrollér Gemini-forbindelsen under Forbindelser.', detail,
                          transient=not known or (unavailable and not known.get('finished_reason')))
    value = envelope.get('structured_output')
    if value is None:
        try:
            value = json.loads(envelope.get('response') or '')
        except ValueError:
            value = None
    if not isinstance(value, dict):
        if envelope.get('denied_actions'):
            raise GeminiError('Gemini kunne ikke levere et svar, fordi den forsøgte en handling, appen ikke tillader. Prøv igen.',
                              'afviste handlinger: ' + _short(envelope.get('denied_actions')), transient=True)
        raise GeminiError('Gemini returnerede ikke et svar i det aftalte format.', 'svar: ' + _short(envelope.get('response')), transient=True)
    return _unpacked(value)


def _unpacked(value):
    """The answer itself when Antigravity packed the model's whole JSON answer, as text, into the schema's one text
    field: {'answer': '{"answer": "…"}'}, the inner object also inside a ```json fence. Seen 2.12.2026 with every
    Spørg answer in Træning (schema with only "answer"); the page showed the raw JSON. Anything else is kept as it is."""
    if not isinstance(value, dict) or len(value) != 1:
        return value
    (key, text), = value.items()
    if not isinstance(text, str):
        return value
    body = text.strip()
    fenced = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', body, re.S)
    if fenced:
        body = fenced.group(1)
    if not body.startswith('{'):
        return value
    try:
        inner = json.loads(body)
    except ValueError:
        return value
    return inner if isinstance(inner, dict) and set(inner) == {key} and isinstance(inner[key], str) else value
