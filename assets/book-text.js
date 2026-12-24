(root) => {
  // Read original list labels as well as text; innerText omits CSS counters.
  const block = /^(P|DIV|SECTION|ARTICLE|H[1-6]|BLOCKQUOTE|LI|FIGCAPTION|TR)$/;
  const skip = /^(SCRIPT|STYLE|NOSCRIPT|BUTTON|INPUT|SELECT|TEXTAREA|IFRAME|AUDIO|VIDEO|NAV)$/;
  const visible = e => {
    if (e.hidden || e.getAttribute('aria-hidden') === 'true') return false;
    const s = getComputedStyle(e);
    return s.display !== 'none' && s.visibility !== 'hidden';
  };
  const alpha = n => {
    let s=''; while(n>0) { n--; s=String.fromCharCode(97+n%26)+s; n=Math.floor(n/26); } return s;
  };
  const label = (n,type) => type==='a' ? alpha(n) : type==='A' ? alpha(n).toUpperCase() : String(n);
  const read = node => {
    if (node.nodeType === 3) return node.textContent;
    if (node.nodeType !== 1 || !visible(node)) return '';
    if (node.tagName === 'BUTTON') return Array.from(node.querySelectorAll('h1,h2,h3,h4,h5,h6')).map(read).join('');
    if (skip.test(node.tagName)) return '';
    if (node.tagName === 'BR') return '\n';
    if (node.tagName === 'OL' || node.tagName === 'UL') {
      let n=Number(node.getAttribute('start') || 1);
      const style=getComputedStyle(node).listStyleType;
      const type=node.getAttribute('type') || (style==='lower-alpha'?'a':style==='upper-alpha'?'A':'1');
      return '\n'+Array.from(node.children).filter(e=>e.tagName==='LI' && visible(e)).map(li=>{
        if(li.hasAttribute('value')) n=Number(li.getAttribute('value'));
        const text=Array.from(li.childNodes).map(read).join('').trim();
        const prefix=style==='none' ? '' : node.tagName==='OL'?label(n++,type)+'. ':'• ';
        return text ? prefix+text : '';
      }).filter(Boolean).join('\n')+'\n';
    }
    if (node.tagName === 'TR') return '\n'+Array.from(node.children).map(read).map(s=>s.trim()).join(' | ')+'\n';
    const text=Array.from(node.childNodes).map(read).join('');
    return block.test(node.tagName) ? '\n'+text+'\n' : text;
  };
  const content=root.querySelector('.page-content-elements') || root;
  return read(content).replace(/[\t ]+/g,' ').replace(/ *\n */g,'\n').replace(/\n{3,}/g,'\n\n').trim();
}
