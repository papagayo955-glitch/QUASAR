---
title: Neural networks and deep learning
kind: concept
dates: from 1943
sort: 1943
summary: Programs made of many simple connected units that learn by adjusting the strength of their connections.
see: language-models: the best-known application; semiconductors: training depends on specialised chips; consciousness: resemblance to brains is loose
added: 2026-12-31
---

An artificial neural network passes numbers through layers of simple units. Each connection has a weight. Training means showing examples, measuring the error in the output, and adjusting every weight slightly to reduce it. A method called backpropagation works out efficiently which way to adjust each one.

## Why depth matters
Yann LeCun, Yoshua Bengio and Geoffrey Hinton explained the appeal in a 2015 review. Earlier systems needed experts to decide which features of an image or sound to look at. Deep networks learn the features themselves, layer by layer, from edges to shapes to objects [@lecun].

The ideas are old. The first mathematical model of such units appeared in 1943, and learning machines were built in the 1950s. What changed was the quantity of data and computing power.

## Weak points
- Networks learn whatever regularities are in the data, including prejudice and accident.
- They can fail in strange ways on examples slightly different from their training.
- It is often hard to say why a network gave a particular answer.
- Large ones are costly to train in money and energy.

## Like a brain?
The original inspiration was biological, but the likeness is loose. Real neurons are far more complicated, and brains learn from much less data. Success at a task does not show that a network does it the way people do.
