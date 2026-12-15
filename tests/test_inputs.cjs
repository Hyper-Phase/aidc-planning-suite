// Run with node --test tests/test_inputs.cjs. No browser, network or API key required.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
new vm.Script(script);

function inputs(fieldMode) {
  const values = {};
  const lookup = id => values[id] ??= {value:'', focus(){}};
  const form = {requestSubmit(){ form.sent = true; }};
  const context = { $:lookup, form, submit:{disabled:false}, byField:()=>fieldMode };
  const block = (from, to) => script.slice(script.indexOf(from), script.indexOf(to,script.indexOf(from)));
  vm.runInNewContext([
    block('const fields=', 'function el('),
    block('function count()', 'fields.forEach('),
    block('function selectMethod()', 'for(const radio'),
    block('const units=', "$('#toggle').onclick"),
    block("$('#clarificationForm').onsubmit", 'form.onsubmit=async'),
    'this.exampleText=example'
  ].join('\n'), context);
  const retry = answers => {
    lookup('#questions').querySelectorAll = () => Object.entries(answers)
      .map(([field,value]) => ({dataset:{field}, value, focus(){}}));
    lookup('#clarificationForm').onsubmit({preventDefault(){}});
  };
  return {...context, retry};
}

test('text and field examples keep their units and use independent inputs', () => {
  for(const mode of [false,true]){
    const { $, requirements, exampleText } = inputs(mode);
    $('#example').onclick();
    assert.equal($('#guide').disabled,!mode);
    assert.equal($('#text').disabled,mode);
    const text = requirements();
    if(!mode) assert.equal(text,exampleText);
    assert.match(text,/GPU count 256/);
    assert.match(text,/capacity 700 kW/);
    assert.match(text,/share 60%/);
    assert.equal($(mode?'#text':'#guide-location').value,'');
  }
});
test('optional estimates stay blank and typed units are supplied once', () => {
  const {$, requirements} = inputs(true);
  $('#example').onclick();
  for(const [k,v] of Object.entries({ambient_mean_c:'',pv_peak_cf:'',roof_m2:'8,000 m²',
    price_usd_kwh:'USD .12/kWh',training_share:'60%',grid_kw:'480 kW'}))
    $('#guide-'+k).value=v;
  $('#extra').value='minimum renewable electricity share 30%';
  assert.equal(requirements(),'Location: Phoenix, Arizona, USA; GPU count 256; usable roof area 8000 m2; grid import capacity 480 kW; backup duration 4 hours; UPS duration 15 minutes; training share 60%; electricity price USD 0.12/kWh; minimum renewable electricity share 30%; prioritize minimum annual cost.');
});
test('clarification handles fractions, percentages and explicit durations in both modes', () => {
  for(const mode of [false,true]) for(const value of ['0.6','60','60%']){
    const { $, requirements, retry, form }=inputs(mode);
    $('#text').value='Site request';
    retry({training_share:value,ups_minutes:'15 minutes',backup_hours:'4 h'});
    assert.equal(form.sent,true);
    assert.match(requirements(),/training share 60%(?:;|$)/);
    assert.match(requirements(),/UPS duration 15 minutes(?:;|$)/);
    assert.match(requirements(),/backup duration 4 hours(?:;|$)/);
  }
});
test('bad values and empty replies do not trigger a request', () => {
  const {fieldValue,retry,form} = inputs(false);
  for(const [field,value] of Object.entries({gpu_count:'255', price_usd_kwh:'-1',roof_m2:'8,00',
    training_share:'150%',grid_kw:'400 MW',ambient_mean_c:'51',pv_peak_cf:'1.2'}))
    assert.throws(()=>fieldValue(field,value));
  assert.equal(fieldValue('ambient_mean_c','0 °C'),'0');
  assert.equal(fieldValue('pv_peak_cf','66%'),'0.66');
  assert.equal(fieldValue('training_share','0.6'),'0.6');
  retry({training_share:' '});
  retry({gpu_count:'7'});
  assert.ok(!form.sent);
});

test('model selection respects the key in use', () => {
  const { $ } = inputs(false);
  const option = personal => ({hasAttribute:()=>personal,selected:personal});
  const model = $('#model');
  model.options = [option(false),option(true)];
  const refresh = vm.runInNewContext(script.slice(script.indexOf('let serverKeyStatus'),script.indexOf("$('#apiKey').oninput")) + '\nupdateKeyStatus', {$});
  $('#apiKey').value='personal';
  refresh();
  assert.equal(model.options[1].disabled,false);
  $('#apiKey').value='  ';
  refresh();
  assert.equal(model.options[1].disabled,true);
  assert.equal(model.options[0].disabled,false);
  assert.equal(model.selectedIndex,0);
});
