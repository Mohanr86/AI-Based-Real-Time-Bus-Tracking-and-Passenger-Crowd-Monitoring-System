module.exports = ({ config }) => ({
  ...config,
  extra: { ...config.extra, mapsConfigured: Boolean(process.env.MAPS_KEY) },
  plugins: [
    ...config.plugins,
    ["react-native-maps", { androidGoogleMapsApiKey: process.env.MAPS_KEY }],
  ],
});
