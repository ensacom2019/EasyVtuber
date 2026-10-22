// Preserved from Teal Coral's existing v10 runtime. Model-specific anchors are
// supplied by characters.json, so other models and local PSDs are unaffected.
(function(root, factory) {
  if(typeof module==='object' && module.exports) module.exports=factory();
  else root.AhogeMotion=factory();
})(typeof self!=='undefined'?self:this, function() {
  function offset(x,y,rootX,rootY,tipY,angle) {
    const u=Math.max(0,Math.min(1,(rootY-y)/Math.max(1,rootY-tipY)));
    if(u===0||angle===0) return [0,0];
    const a=angle*u*u,dx=x-rootX,dy=y-rootY;
    return [dx*(Math.cos(a)-1)-dy*Math.sin(a),dx*Math.sin(a)+dy*(Math.cos(a)-1)];
  }
  function step(state,target,dt) {
    dt=Math.max(0,Math.min(1/30,dt));
    state.velocity+=(target-state.angle)*42*dt;
    state.velocity*=Math.exp(-8*dt);
    state.angle=Math.max(-0.10,Math.min(0.10,state.angle+state.velocity*dt));
    return state.angle;
  }
  return {offset,step};
});
