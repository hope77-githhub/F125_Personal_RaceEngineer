import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  esbuild: { minifyIdentifiers: false },   // names stay readable in the stacks a user's bug log holds
})
