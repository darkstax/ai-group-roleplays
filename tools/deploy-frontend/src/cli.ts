#!/usr/bin/env node
/**
 * deploy-frontend CLI entry point.
 *
 * When invoked with no command (or a flag as first arg), defaults to "full".
 *
 * Future commands (not yet implemented):
 *   full    – build frontend + deploy to server (default)
 *   assets  – push individual asset file(s)
 *   build   – local frontend build only
 *   status  – check server connectivity / deployed version
 */
import { resolveDefaultCommand } from "./index.js";

const [, , rawCommand] = process.argv;
const command = resolveDefaultCommand(rawCommand);

// Placeholder – commands will be implemented in later tasks.
console.log(`[deploy-frontend] command: ${command}`);
