global.window = {};
const fs=require('fs'), vm=require('vm'), path=require('path');
const UPSTREAM = process.env.RPA_SRC || path.join(__dirname, '..', 'upstream', 'riemann-proof-atlas');
process.chdir(UPSTREAM);
const ctx={window:{},process}; vm.createContext(ctx);
for (const f of ['docs/data.js','docs/manim-captions.js']) vm.runInContext(fs.readFileSync(f,'utf8'), ctx);
const out={course:ctx.window.COURSE, math:ctx.window.COURSE_MATH, captions:ctx.window.MANIM_CAPTIONS, lessons:{}, labs:{}};
function read(dir){ const o={}; for(const f of fs.readdirSync(dir).sort()){ if(!f.endsWith('.json'))continue; Object.assign(o, JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'))); } return o; }
out.lessons=read('lessons'); out.labs=read('labs');
fs.writeFileSync(path.join(__dirname, '..', 'data', 'content.json'), JSON.stringify(out));
console.log('course',out.course.length,'lessons',Object.keys(out.lessons).length,'labs',Object.keys(out.labs).length,'captions',Object.keys(out.captions).length);
