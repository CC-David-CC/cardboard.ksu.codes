/** Derived physical pieces. The saved document remains grid occupancy. */
export function layerPieces(cells){
  const order=(a,b)=>a[1]-b[1]||a[0]-b[0];
  const remaining=new Map([...cells].sort(order).map(([x,y])=>[`${x},${y}`,[x,y]])),result=[];
  while(remaining.size){
    const seed=remaining.values().next().value,stack=[seed],found=[];
    remaining.delete(seed.join(','));
    while(stack.length){
      const [x,y]=stack.pop();found.push([x,y]);
      for(const [a,b] of [[x-1,y],[x+1,y],[x,y-1],[x,y+1]]){
        const key=`${a},${b}`;
        if(remaining.has(key)){stack.push(remaining.get(key));remaining.delete(key);}
      }
    }
    result.push(found.sort(order));
  }
  return result;
}
