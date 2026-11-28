"""Offline ranking metrics against human-labelled catalogue relevance, no invented labels."""
import math

def metrics(ranked,relevant,k=10):
    if k<1 or not relevant:raise ValueError('Positive k and labelled relevant products required')
    top=list(dict.fromkeys(ranked))[:k]
    hits=[int(x in relevant) for x in top]
    dcg=sum(h/math.log2(i+2) for i,h in enumerate(hits))
    ideal=sum(1/math.log2(i+2) for i in range(min(k,len(relevant))))
    return {'precision_at_k':sum(hits)/k,'recall_at_k':sum(hits)/len(relevant),'ndcg_at_k':dcg/ideal}
