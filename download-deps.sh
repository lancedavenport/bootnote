#!/bin/bash

# Create vendor directory
mkdir -p static/vendor

# Download Quill
curl -o static/vendor/quill.js "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.js"
curl -o static/vendor/quill.js.map "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.js.map"
curl -o static/vendor/quill.bubble.css "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.bubble.css"
curl -o static/vendor/quill.bubble.css.map "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.bubble.css.map"

# Download Highlight.js
curl -o static/vendor/highlight.min.js "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/highlight.min.js"
curl -o static/vendor/default.min.css "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/styles/default.min.css"
curl -o static/vendor/github.min.css "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/styles/github.min.css"
curl -o static/vendor/atom-one-light.min.css "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/styles/atom-one-light.min.css"

echo "Done! Files saved to static/vendor/"