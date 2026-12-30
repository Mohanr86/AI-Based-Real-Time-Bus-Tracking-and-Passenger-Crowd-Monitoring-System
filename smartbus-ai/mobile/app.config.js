module.exports = ({ config }) => ({
  ...config,
  plugins: [
    ...config.plugins,
    ["react-native-maps", { androidGoogleMapsApiKey: process.env.MAPS_KEY }],
  ],
});
