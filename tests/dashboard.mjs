// Exercise report calculations and event handlers without opening a browser.
// Run against the local, trusted output with Node.js 18 or newer.
import { readFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';
import vm from 'node:vm';

const html = readFileSync(new URL('../index.html', import.meta.url),'utf8');
const [data,code] = [...html.matchAll(/<script[^>]*>([\s\S]+?)<\/script>/g)].map(m=>m[1]);
const elements = {};
for(const [,name] of html.matchAll(/ id="(\w+)"/g)){
    elements[name] = {value:"",clientWidth:560,clientHeight:245, attributes:{},
        setAttribute(k,v){this.attributes[k]=v}, querySelectorAll(){return []},
        showModal(){this.open=true},close(){this.open=false}};
}
elements.data.textContent=data;
elements.period.value="0";
elements.coverage.value="all";
let output, filename, click;
const document = {
    getElementById:id=>elements[id],
    createElement:()=>({click(){filename=this.download}}),
    addEventListener(k,fn){if(k==="click")click=fn}
};
const context = vm.createContext({
    document, ResizeObserver:class{ observe(){} },Blob,
    URL:{createObjectURL(data){output=data; return "test"},revokeObjectURL(){}},
    setTimeout:fn=>fn()
});
const run=src=>vm.runInContext(src,context,{timeout:4000});
run(code);
const el=elements;
assert.match(el.lead.innerHTML,/49\.4%/);
assert.match(el.lead.innerHTML,/31\.8%/);
assert.match(el.kpis.innerHTML,/239\.17B/);
assert.equal(+el.pair.value,7);
assert.match(el.effects.innerHTML,/25\.48M/);
assert.match(el.driver.innerHTML,/4\.32%/);
el.count.onclick({target:{id:'count'}});
assert.match(el.peak.innerHTML,/112\.82M/);
el.rate.onclick({target:{id:'rate'}});
assert.match(el.peak.innerHTML,/0\.543%/);
run("details(1)"); assert.equal(el.dname.textContent,'Bank of India');
assert.equal(el.drows.innerHTML.split('<tr>').length,13);
el.close.onclick();assert.equal(el.detail.open,false);
for(const mode of ['all','fixed']){
    el.coverage.value=mode;
    for(let q=0;q<=4;q++){
        el.period.value=String(q);el.period.onchange();
        assert.equal(run('grouped.length'), q===0?12:3);
        if(mode==='fixed')assert.equal(run('members.length'),44);
        if(mode==='all'&&q===0)assert.equal(run('members.length'),58);
        for(const m of run("months.filter(i=>i>0)")){
            el.pair.value=String(m);el.pair.onchange();
            const values=[...el.effects.innerHTML.matchAll(/<b class="[^"]*">([^<]+)M<\/b>/g)]
                .map(a=>Number(a[1].replace('−','-')));
            assert.equal(values.length,4);
            assert.ok(Math.abs(values[0]-values[1]-values[2]-values[3])<0.021);
        }
        el.export.onclick();
        const rows=(await output.text()).split('\r\n').slice(1);
        assert.equal(rows.length,run("members.length"));
        assert.ok(Math.abs(rows.reduce((n,r)=>n+Number(r.split('"').at(-2)),0)-1)<1e-6);
        assert.match(filename,/\.csv$/);
        el.next.onclick();assert.match(el.showing.textContent,/9–16/);el.previous.onclick();
        for(const width of [230,340,560,750]){
            el.trend.clientWidth=width;run('drawTrend()');
            assert.doesNotMatch(el.trend.innerHTML,/NaN|undefined|Infinity/);
        }
    }
}
el.query.value='bank of india';el.query.oninput();
click({target:{closest:s=>s==='[data-key]'?{dataset:{key:'rate'}}:null}});
assert.match(el.body.innerHTML,/Bank of India/);
el.query.value='unknown name';el.query.oninput();assert.equal(el.export.disabled,true);
el.viewAll.onclick();assert.equal(el.export.disabled,false);
console.log('Dashboard unit tests passed across 10 filter combinations and 4 chart widths.');
