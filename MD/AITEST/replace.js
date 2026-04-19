const fs = require('fs');
const glob = require('glob');

const files = glob.sync('src/app/pages/*.tsx');

files.forEach(file => {
  let content = fs.readFileSync(file, 'utf8');
  content = content.replace(/bg-card\/40 backdrop-blur-sm/g, 'bg-card shadow-sm');
  content = content.replace(/border-border\/50/g, 'border-border/60');
  content = content.replace(/bg-secondary\/30/g, 'bg-secondary/50');
  content = content.replace(/bg-background\/50 backdrop-blur-md/g, 'bg-card border-b border-border/60 shadow-sm');
  content = content.replace(/bg-\[#0a0a0c\]/g, 'bg-background');
  content = content.replace(/bg-background\/30 backdrop-blur-sm/g, 'bg-card');
  content = content.replace(/border-border\/30/g, 'border-border/50');
  fs.writeFileSync(file, content);
});

console.log('Done!');
