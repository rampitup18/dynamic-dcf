/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    // In production, BACKEND_URL is set to the Render service URL.
    // In development it falls back to localhost.
    const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000';
    return [
      {
        source: '/api/:path*',
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
