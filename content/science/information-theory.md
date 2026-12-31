---
title: Information theory
kind: concept
dates: 1948
sort: 1948
summary: A mathematical way to measure information and the limits on storing and sending it.
see: internet: relies on its limits and codes; encryption: Shannon also worked on secrecy; dna: often described in its terms; language-models: trained to reduce uncertainty about the next word
added: 2026-12-31
---

Claude Shannon's 1948 paper treated communication as a problem of choice: a message is one selected from a set of possible messages [@shannon]. The less predictable the message, the more information it carries. He measured this in bits, a word he credited to John Tukey.

## Two results
First, there is a limit to how far a message can be compressed without loss, set by its unpredictability, which he called entropy. English text is quite predictable, so it compresses well.

Second, every channel has a capacity. Below it, clever coding can make errors as rare as you like, even over a noisy line. Above it, errors cannot be avoided. The proof showed that good codes exist without saying how to build them. That took engineers several more decades.

## Where it is used
File compression, mobile phones, deep-space communication and storage all rest on it. Its tools are also used in statistics, neuroscience and machine learning.

## What it does not measure
Shannon set meaning aside on purpose. A random string can hold more information, in his sense, than a poem. Applying the theory to human understanding therefore needs care, because the technical word and the everyday word are not the same.
