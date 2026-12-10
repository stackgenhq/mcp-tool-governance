# MCP tool governance extension

| | |
|---|---|
| Extension id | `io.github.stackgenhq/tool-governance` |
| Legacy alias | `com.stackgen.guild/tool-governance` |
| Current version | `1` |
| Status | Draft. Implemented by the StackGen Aiden MCP gateway on MCP `2025-11-25` and `2026-07-28`. |
| Schema | [`schema/tool-governance.v1.schema.json`](schema/tool-governance.v1.schema.json) (JSON Schema 2020-12) |
| Site | <https://stackgenhq.github.io/mcp-tool-governance/> |

An open extension to the [Model Context Protocol](https://modelcontextprotocol.io)
for governing tool calls: it lets a client tie a `tools/call` to the
conversation turn it belongs to, and lets a server say whether governance
allowed it, denied it, or is waiting for a person to approve it.

## What it does

An MCP server that enforces policy on tool calls (allow, deny, ask a human)
needs two things the base protocol does not carry:

1. **Who is calling, inside which turn.** A client attaches a *binding* to
   `tools/call` `params._meta`, so the server can tie the call to a recorded
   conversation turn, log the decision against it, and replay it after a human
   approves.
2. **What governance decided.** The server attaches a *decision* to the
   `tools/call` result `_meta`, so the client can show "denied", "waiting for
   approval" or "auto-approved" without parsing error text.

Both ride `_meta` under the extension id. Model-visible tool arguments never
carry governance data, so a model cannot forge a binding.

## Wire format

### Capability

A server advertises the extension in `capabilities.extensions` (in the
`initialize` result on `2025-11-25`, and in `server/discover` on `2026-07-28`):

```json
"extensions": {
  "io.github.stackgenhq/tool-governance": {
    "versions": [1],
    "metaKeys": ["io.github.stackgenhq/tool-governance", "com.stackgen.guild/tool-governance"]
  }
}
```

`versions` lists the binding versions the server accepts. `metaKeys` lists the
`_meta` keys it reads, preferred first. See [`examples/capability.json`](examples/capability.json).

### Binding (client to server)

`params._meta["io.github.stackgenhq/tool-governance"]` on `tools/call`:

| Field | Required | Meaning |
|---|---|---|
| `version` | yes | Extension version. `1`. |
| `session_id` | yes | Conversation the call belongs to. |
| `turn_id` | yes | Logical turn within the conversation. |
| `batch_id` | yes | Framework attempt that issued the call. |
| `tool_call_id` | yes | The agent's id for this call within the turn. |
| `suppress_approval_request` | no | Refuse a human-gated call instead of opening an approval. |
| `monitor_id` | no | Monitor grant for calls after the turn ended. Needs `suppress_approval_request: true`; forbids `approved_id`. |
| `approved_id` | no | Approval id, on an approved replay only. |

See [`examples/tools-call-request.json`](examples/tools-call-request.json).

### Decision (server to client)

`result._meta["io.github.stackgenhq/tool-governance"]` on the `tools/call` result:

| `decision` | Extra fields | Result | Meaning |
|---|---|---|---|
| `allow` | none | normal result | Automated policy ran the call without a person. |
| `deny` | `reason` | `isError: true` | The call was refused. |
| `needs_approval` | `approval_id`, `reason` | `isError: true` | Nothing ran. Replay with `approved_id` after approval. |

Every decision also carries `version`. A server MUST remove any decision an
upstream server put in a result it relays: only the governing server speaks
for governance. See `examples/tools-call-result-*.json`.

## Rules

### Receivers

- **Required fields only are enough.** A binding with just the required fields
  is complete.
- **Unknown fields are ignored.** Receivers MUST ignore properties they do not
  know, in the binding, the decision and the capability. They MUST NOT grant
  anything based on them. The schema therefore sets no
  `additionalProperties: false`.
- **Unsupported versions are refused.** A server that receives a `version` it
  does not list in its capability MUST NOT run the call. It returns an MCP
  error result (`isError: true`) whose text names the supported versions. It
  MUST NOT guess or downgrade.
- **Invalid bindings are refused** the same way: a missing or blank required
  field, an optional id (`monitor_id`, `approved_id`) that is present but
  blank, a wrong type, or a forbidden field combination. Absent and blank are
  not the same: send an optional field only when it has a value.

### Versioning

- `version` is a single integer major version.
- **Additive changes keep the version**: a new optional field in the binding, a
  new optional field in a decision, a new capability setting. Older receivers
  ignore them by the rule above.
- **Breaking changes bump the version**: a new required field, a changed
  meaning or type, a new `decision` value that clients must handle, a removed
  field. A server MAY accept several versions at once and lists them in
  `capabilities.extensions[...].versions`. A client picks the highest version
  it shares with the server.
- Each major version has its own schema file (`tool-governance.v<N>.schema.json`).
  Published schema files never change incompatibly.

### Identifier

The id follows the MCP registry's `io.github.<owner>` convention: it is backed
by the `stackgenhq` GitHub organization, which publishes this specification.
The extension started inside Aiden under the legacy key
`com.stackgen.guild/tool-governance`, which servers keep accepting.

Compatibility with the legacy id:

- Servers read the binding under the extension id first, then the legacy id.
- If both are present the server reads both. Copies that name the same call
  are fine, even if one carries fields the server does not know (those are
  ignored). Copies that name different calls are refused (`conflicting_keys`).
- A server answers under the key the client used, and under both keys when the
  client sent both or the call carried no binding.
- The legacy id is accepted until every client in the field sends the open id.
  Removing it is announced by dropping it from `metaKeys` in the capability
  first.

## Conformance

[`conformance/cases.json`](conformance/cases.json) lists language-neutral
cases: binding files under `conformance/valid` and `conformance/invalid`, and
whether a server must accept or refuse each one (with the refusal reason). A
conforming server, and the schema itself, must agree with every case.

This repository's CI checks the schema against every case and example on each
change (`scripts/check.py`). To check a server, send each binding file as
`tools/call` `params._meta["io.github.stackgenhq/tool-governance"]` and compare
the outcome with the case. The Aiden MCP gateway runs these cases on both MCP
protocol versions and under both keys before each release.

## Implementations

- **StackGen Aiden MCP gateway**: server, version 1, both protocol versions.
- **StackGen Aiden agents runtime**: client, version 1, legacy key.

Open a pull request to add yours.

## Changes

See [CHANGELOG.md](CHANGELOG.md). Version 1 is a draft until it is tagged
`v1.0.0`; until then a change may still alter version 1 in place.

## License

[Apache License 2.0](LICENSE).
