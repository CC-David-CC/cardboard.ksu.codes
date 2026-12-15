import test from 'node:test';
import assert from 'node:assert/strict';
import {apply,line,maxLayers,repeat,sameModel,shape,suggestName,validate} from '../webos/workshop/model.mjs';
import {SaveQueue} from '../webos/workshop/saves.mjs';

const empty={name:'Studio',width_cells:16,depth_cells:20,tile_size_um:12700,thickness_um:3000,layers:{}};
const one=apply(empty,[{z:0,cells:[[3,4]]}]);
const two=apply(one,[{z:0,cells:[[4,4]]}]);

test('copies and new grids suggest the first free title without changing earlier titles',()=>{
  const titles=new Set(['Untitled study','Column Hall','column hall 2','Column Hall 4']);
  assert.equal(suggestName('Untitled study',titles),'Untitled study 2');
  assert.equal(suggestName('Column Hall',titles),'Column Hall 3');
  assert.equal(suggestName('Garden Court',titles),'Garden Court');
  assert.equal(titles.size,4);
  const long='🏛'.repeat(100);
  assert.equal(suggestName(long,[long]),'🏛'.repeat(98)+' 2');
});

test('fast diagonal passes touch every successive edge in both directions',()=>{
  for (const end of [[7,3],[3,7],[7,0],[0,7],[0,0],[7,7]]) {
    const origin=[3,3];
    for (const [a,b] of [[origin,end],[end,origin]]) {
      const drag=line(a,b);
      assert.deepEqual(drag[0],a);
      assert.deepEqual(drag.at(-1),b);
      assert.equal(drag.length,1+Math.abs(b[0]-a[0])+Math.abs(b[1]-a[1]));
      for (let i=1;i<drag.length;i++)
        assert.equal(Math.abs(drag[i][0]-drag[i-1][0])+Math.abs(drag[i][1]-drag[i-1][1]),1);
    }
  }
});

test('door, window sill and repeated outlines respect the footprint and remove only their spans',()=>{
  const walls=apply(empty,shape('outline',[6,8],[1,2],0,8));
  assert.equal(walls.layers[0].length,22);
  const door=apply(walls,shape('door',[2,8],[4,8],0,6));
  const room=apply(door,shape('window',[6,4],[6,5],0,3,2));
  assert.deepEqual(Object.values(room.layers).map(c=>c.length),[19,19,17,17,17,19,22,22]);
  const [stack,z]=repeat(room,0,2);
  assert.equal(z,9);
  assert.deepEqual(stack.layers[9],room.layers[0]);
  assert.equal(room.layers[9],undefined);
  const raised=apply(room,[{z:9,cells:[[0,0]]}]);
  assert.throws(()=>repeat(raised,0,2),/occupied/);
  assert.deepEqual(raised.layers[9],[[0,0]]);
});

test('terrain runs out of material and never creates an inverted contour',()=>{
  const layers=apply(empty,shape('terrain',[2,3],[10,9],5,30)).layers;
  assert.deepEqual(Object.keys(layers),['5','6','7','8']);
  assert.deepEqual(Object.values(layers).map(c=>c.length),[63,35,15,3]);
  assert.deepEqual(layers[8],[[5,6],[6,6],[7,6]]);
});

test('work limits stop a huge repeat or slab atomically and permit sparse tall stacks',()=>{
  const fine={...empty,thickness_um:1,width_cells:48,depth_cells:48,tile_size_um:6350};
  const sparse=apply(fine,[{z:304799,cells:[[47,47]]}]);
  assert.equal(maxLayers(fine),304800);
  validate(sparse);
  validate({...sparse,name:'🏛'.repeat(100)});
  assert.throws(()=>validate({...sparse,name:'🏛'.repeat(101)}),/100 characters/);
  assert.throws(()=>apply(fine,[{z:304800,cells:[[1,2]]}]),/layer/);
  assert.throws(()=>validate({...fine,depth_cells:49}),/large/);
  assert.throws(()=>validate({...sparse,width_cells:40}),/lost/);
  assert.throws(()=>repeat({...one,thickness_um:1},0,4096),/4,096/);
  assert.throws(()=>apply(fine,shape('slab',[0,0],[47,47],0,4096)),/250,000/);
  assert.deepEqual(fine.layers,{});
  assert.deepEqual(one.layers,{0:[[3,4]]});
});

test('a draft compares its normalized content, including project settings',()=>{
  assert.ok(sameModel(one,JSON.parse(JSON.stringify(one))));
  assert.equal(sameModel(one,{...one,layers:{1:[[3,4]]}}),false);
  for (const field of ['name','thickness_um','width_cells','depth_cells','tile_size_um'])
    assert.equal(sameModel(one,{...one,[field]:one[field]+1}),false);
});

test('one explicit save accepts one snapshot even when more edits arrive',async()=>{
  const writes=[];
  let finish;
  const queue=new SaveQueue({save(r){
    writes.push(r);
    return new Promise(resolve=>{finish=resolve;});
  }},()=>{},()=>false,()=>{});
  queue.reset('item',empty,null);
  queue.mark(one);
  assert.equal(writes.length,0);
  const first=queue.save(), again=queue.save();
  queue.mark(two);
  assert.equal(writes.length,1);
  assert.deepEqual(JSON.parse(new TextDecoder().decode(writes[0].data)),one);
  finish({acceptedRevision:'item.1'});
  assert.deepEqual(await Promise.all([first,again]),[true,true]);
  assert.ok(queue.dirty);
  queue.mark({...one,layers:{0:[[3,4]]}});
  assert.equal(queue.dirty,false);
  await queue.save();
  assert.equal(writes.length,1);
  queue.mark(two);
  const second=queue.save();
  assert.equal(writes[1].expectedRevision,'item.1');
  finish({acceptedRevision:'item.2'});
  assert.ok(await second);
  assert.equal(queue.dirty,false);
});

test('a timeout stays unresolved until an authenticated read, including on the first save',async()=>{
  let lookups=0, writes=0;
  const queue=new SaveQueue({
    async save(){writes++;throw Object.assign(Error('No reply'),{status:408});},
    async open(){
      if (++lookups===1) throw Error('Still offline');
      return {acceptedRevision:'item.1',data:new TextEncoder().encode(JSON.stringify(one))};
    }
  },()=>{},()=>false,()=>{});
  queue.reset('item',one,null);
  assert.equal(await queue.save(),false);
  assert.ok(queue.uncertain);
  assert.ok(queue.dirty);
  assert.equal(await queue.save(),true);
  assert.equal(writes,1);
  assert.equal(lookups,2);
  assert.equal(queue.revision,'item.1');
  assert.equal(queue.dirty,false);
});
