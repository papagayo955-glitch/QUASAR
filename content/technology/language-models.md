---
title: Large language models
kind: concept
dates: from 2017
sort: 2017
summary: Neural networks trained to predict text, which acquire wide abilities along with a tendency to state falsehoods fluently.
see: neural-networks: the underlying technique; information-theory: prediction and compression are linked; ai-risk: the wider debate; machine-mind: does fluent conversation show thought; disinformation: cheap persuasive text
added: 2026-12-31
---

A language model is trained to predict the next piece of text. Doing that well across much of what people have written turns out to require grammar, facts and some patterns of reasoning. Most current models use the transformer design introduced in 2017, which lets every word in a passage be weighed against every other [@vaswani]. A second stage of training, using human judgements, makes them follow instructions.

## Why they make things up
The training goal is plausible text, not truth. When a model lacks the facts it can produce a confident invention, such as a reference to a paper that does not exist. Connecting it to search or databases reduces this but does not end it.

## The debate over understanding
Emily Bender and her co-authors warned that fluent output invites people to see meaning where there is only pattern, and raised concerns about bias, cost and undocumented training data [@bender]. Others reply that predicting text this well may require something like internal models of the world. Researchers looking inside networks have found some structured representations, and the question remains open.

## Using them sensibly
Treat an answer as a draft from a well-read assistant who never says how sure they are. Check what matters against a source. This encyclopedia was itself written with a language model, and that is why its references are listed.
