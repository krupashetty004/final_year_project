import type {Product} from './liveApi';
export type CatalogueSnapshot={products:Product[];fetchedAt:number};
// Per mounted customer session; no token, query, address, cart, availability
// or price written to browser persistent storage. Only exact prior queries.
export class CatalogueCache {
  private entries=new Map<string,CatalogueSnapshot>();
  private key(query:string){return query.trim().normalize('NFKC').toLowerCase()}
  put(query:string,products:Product[]){
    const key=this.key(query);
    const safe=products.slice(0,100).map(({id,name,brand,category,unit_type,pack_size_value,pack_size_unit})=>({id,name,brand,category,unit_type,pack_size_value,pack_size_unit}));
    const snapshot={products:safe,fetchedAt:Date.now()};
    this.entries.delete(key);this.entries.set(key,snapshot);
    while(this.entries.size>8){const first=this.entries.keys().next().value;if(first!==undefined)this.entries.delete(first);else break}
    return snapshot;
  }
  get(query:string){const key=this.key(query),entry=this.entries.get(key);if(!entry)return null;
    if(Date.now()-entry.fetchedAt>30*60*1000){this.entries.delete(key);return null}
    return entry;
  }
}
