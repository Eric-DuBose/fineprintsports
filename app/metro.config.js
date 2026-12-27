// The season machine is the website's own file (site/public/app/nhl-sim.js), so Metro has to watch that folder too.
const { getDefaultConfig } = require("expo/metro-config");
const path = require("path");
const config = getDefaultConfig(__dirname);
config.watchFolders = [...(config.watchFolders ?? []), path.resolve(__dirname, "../site/public/app")];
module.exports = config;
