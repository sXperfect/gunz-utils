### Standardized HealthStatus model

Add `gunz_utils.HealthStatus`, a pydantic model for the diagnostic payload
returned by MCP `check_health` tools: `status` (`HEALTHY`/`UNHEALTHY`),
`message`, boolean `checks` mapping, and `version`. The
`hyperhedron-youtrack-mcp` and `hyperhedron-jules-mcp` servers already emit
this shape.
