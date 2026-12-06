# Use Apify's pre-built Playwright image with Chromium and Node 22
FROM apify/actor-node-playwright-chrome:22

# Set working directory
WORKDIR /home/apify/apify-server

# Copy package files
COPY package.json ./package.json
COPY src/ ./src/

# Install dependencies (if any extra ones are needed beyond playwright)
# Note: The base image already has playwright installed, but if you have other deps:
# RUN npm install

# Run the main script
CMD ["node", "src/main.js"]
