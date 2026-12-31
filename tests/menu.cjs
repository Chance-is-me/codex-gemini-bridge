const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const src=fs.readFileSync(__dirname+'/../extension/desktop/menu.js','utf8');
const ctx={URL};vm.createContext(ctx);vm.runInContext(src,ctx);
const sample=n=>({slot:n,email:'p'+n+'@example.invalid'});
assert.equal(ctx.unambiguous([sample(4),sample(3),sample(4)]).length,2);
assert.equal(ctx.unambiguous([sample(4),{slot:4,email:'conflict@example.invalid'}]).length,0);
assert.equal(ctx.unambiguous([sample(4),{slot:1,email:sample(4).email}]).length,0);
assert.equal(ctx.unambiguous([sample(4),{slot:null,email:'noindex@example.invalid'}])[0].slot,4);
console.log('Explicit slots and ambiguous labels tested');
