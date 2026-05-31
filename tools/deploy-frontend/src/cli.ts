#!/usr/bin/env node
/**
 * deploy-frontend CLI entry point.
 *
 * When invoked with no command (or a flag as first arg), defaults to "full".
 *
 * Commands:
 *   full    – build frontend + deploy to server (default)
 *   build   – local frontend build only
 *   deploy  – deploy pre-built assets to server
 *   status  – check server connectivity / deployed version
 *   restart – restart remote services
 *   verify  – post-deploy health check
 */
import { resolveDefaultCommand } from "./index.js";

const [, , rawCommand] = process.argv;
const command = resolveDefaultCommand(rawCommand);

// Placeholder – commands will be implemented in later tasks.
console.log(`[deploy-frontend] command: ${command}`);
