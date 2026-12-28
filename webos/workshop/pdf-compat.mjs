// The bundled PDF reader uses Map upsert on both the page and worker.
// Older classroom browsers can run the rest of the reader without this API.
// Only install it in the workshop's own browsing context when absent.
for (const type of [Map, WeakMap]) {
  const proto=type.prototype;
  if (typeof proto.getOrInsertComputed==='function') continue;
  Object.defineProperty(proto,'getOrInsertComputed',{
    configurable:true,writable:true,
    value:function getOrInsertComputed(key, factory) {
      if (typeof factory!=='function') throw new TypeError('Expected a callback');
      if (proto.has.call(this,key)) return proto.get.call(this,key);
      if (type===Map && key===0) key=0;
      const value=factory(key);
      proto.set.call(this,key,value);
      return value;
    }
  });
}
