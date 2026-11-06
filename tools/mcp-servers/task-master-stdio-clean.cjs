// Purify stdout for MCP stdio protocol: redirect any rogue console.log/info/warn to stderr
// while keeping process.stdout.write intact for MCP StdioServerTransport JSON-RPC frames.
const util = require("util");
const writeStderr = (...args) => {
  process.stderr.write(util.format(...args) + "\n");
};
console.log = writeStderr;
console.info = writeStderr;
console.warn = writeStderr;

process.env.TASK_MASTER_TOOLS = process.env.TASK_MASTER_TOOLS || "all";
require("./node_modules/task-master-ai/dist/mcp-server.js");
