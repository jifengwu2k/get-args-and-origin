# -*- coding: utf-8 -*-
# Copyright (c) 2026 Jifeng Wu
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Compatibility helpers for ``typing.get_origin`` and ``typing.get_args``.

On Python 3.8+, this module re-exports the standard-library implementations.
On older Pythons, it backports the older ``typing`` constructs and normalizes
``Final``, ``Literal``, and ``Annotated`` to their ``typing_extensions`` forms.
"""

from __future__ import absolute_import

import collections
import sys

if sys.version_info >= (3, 3):
    import collections.abc as _collections_abc
else:
    _collections_abc = collections

__all__ = ['get_origin', 'get_args']


if sys.version_info >= (3, 8):
    from typing import get_args, get_origin
else:
    import typing as _typing
    import typing_extensions as _typing_extensions

    _MISSING = object()

    Union = _typing.Union
    Tuple = _typing.Tuple
    Callable = _typing.Callable
    TypeVar = _typing.TypeVar
    Generic = _typing.Generic
    Final = _typing_extensions.Final
    Literal = _typing_extensions.Literal
    Annotated = _typing_extensions.Annotated

    _CALLABLE_ORIGIN = _collections_abc.Callable
    _UnionAlias = getattr(_typing, '_Union', type(Union))

    _ORIGIN_MAP = {
        _typing.List: list,
        _typing.Dict: dict,
        _typing.Set: set,
        _typing.FrozenSet: frozenset,
        _typing.Tuple: tuple,
        _typing.Type: type,
        _typing.Deque: collections.deque,
        _typing.DefaultDict: collections.defaultdict,
        _typing.Counter: collections.Counter,
        _typing.Callable: _CALLABLE_ORIGIN,
    }
    if sys.version_info >= (3, 7):
        _ORIGIN_MAP[_typing.OrderedDict] = collections.OrderedDict
        _ORIGIN_MAP[_typing.ChainMap] = collections.ChainMap
    elif sys.version_info >= (3, 5):
        _ORIGIN_MAP[_typing.ChainMap] = collections.ChainMap

    if sys.version_info >= (3, 7):
        _FinalAliasType = type(Final[int])
        _LiteralAliasType = type(Literal[0])
        _AnnotatedAliasType = type(Annotated[int, '__typing_compat__'])
        GenericMeta = None
        CallableMeta = None
        TupleMeta = None

        def _is_tuple_type(tp):
            origin = _attribute(tp, '__origin__')
            extra = _attribute(tp, '__extra__')
            return tp is Tuple or origin is tuple or extra is tuple

        def _is_callable_type(tp):
            origin = _attribute(tp, '__origin__')
            extra = _attribute(tp, '__extra__')
            return tp is Callable or origin is _CALLABLE_ORIGIN or extra is _CALLABLE_ORIGIN

        def _is_final_type(tp):
            origin = _attribute(tp, '__origin__')
            return tp is not Final and origin is Final

        def _is_literal_type(tp):
            origin = _attribute(tp, '__origin__')
            return tp is not Literal and origin is Literal

    else:
        GenericMeta = _typing.GenericMeta
        CallableMeta = _typing.CallableMeta
        TupleMeta = _typing.TupleMeta
        _AnnotatedAliasType = _typing_extensions.AnnotatedMeta

        if sys.version_info >= (3, 4):
            _FinalAliasType = _typing_extensions._Final
            _LiteralAliasType = _typing_extensions._Literal
        else:
            _FinalAliasType = _typing._Final
            _LiteralAliasType = _typing._Literal

        def _is_tuple_type(tp):
            origin = _attribute(tp, '__origin__')
            extra = _attribute(tp, '__extra__')
            return tp is Tuple or origin is tuple or extra is tuple or type(tp) is TupleMeta

        def _is_callable_type(tp):
            origin = _attribute(tp, '__origin__')
            extra = _attribute(tp, '__extra__')
            return tp is Callable or origin is _CALLABLE_ORIGIN or extra is _CALLABLE_ORIGIN or type(tp) is CallableMeta

        def _is_final_type(tp):
            if tp is Final:
                return False
            subtype = _attribute(tp, '__type__')
            return subtype is not _MISSING and type(tp) is _FinalAliasType

        def _is_literal_type(tp):
            if tp is Literal:
                return False
            values = _attribute(tp, '__values__')
            return values is not _MISSING and type(tp) is _LiteralAliasType

    def _is_annotated_type(tp):
        if tp is Annotated:
            return False
        metadata = _attribute(tp, '__metadata__')
        return metadata is not _MISSING and type(tp) is _AnnotatedAliasType

    def _is_generic_type(tp):
        origin = _attribute(tp, '__origin__')
        return (
            origin is not _MISSING or
            (GenericMeta is not None and isinstance(tp, GenericMeta))
        ) and not (
            _is_union_type(tp) or
            _is_tuple_type(tp) or
            _is_callable_type(tp) or
            _is_final_type(tp) or
            _is_literal_type(tp) or
            _is_annotated_type(tp)
        )

    def _attribute(obj, name):
        value = getattr(obj, name, _MISSING)
        if value is None:
            return _MISSING
        return value

    def _normalize_origin(origin):
        extra = _attribute(origin, '__extra__')
        if extra is not _MISSING:
            return extra
        return _ORIGIN_MAP.get(origin, origin)

    def _is_union_type(tp):
        if tp is Union:
            return True
        origin = _attribute(tp, '__origin__')
        if origin is Union:
            return True
        return type(tp) is _UnionAlias

    def _get_parameters(tp):
        params = _attribute(tp, '__parameters__')
        if params is _MISSING:
            return ()
        return params

    def _gorg(tp):
        current = tp
        while _attribute(current, '__origin__') is not _MISSING:
            current = current.__origin__
        return _normalize_origin(current)

    def _replace_arg(arg, tvars, args):
        if tvars is None:
            tvars = []
        if _is_union_type(arg):
            return _union_subs_tree(arg, tvars, args)
        if _is_tuple_type(arg):
            return _tuple_subs_tree(arg, tvars, args)
        if _is_generic_type(arg):
            return _generic_subs_tree(arg, tvars, args)
        if isinstance(arg, TypeVar):
            for i, tvar in enumerate(tvars):
                if arg == tvar:
                    return args[i]
        return arg

    def _subs_tree(cls, tvars=None, args=None):
        current = _attribute(cls, '__origin__')
        if current is _MISSING and not _is_union_type(cls) and not _is_tuple_type(cls):
            return cls

        orig_chain = []
        while _attribute(current, '__origin__') is not _MISSING:
            orig_chain.append(current)
            current = current.__origin__

        tree_args = []

        def _get_inner_args(inner):
            if _is_union_type(inner):
                cls_args = _attribute(inner, '__union_params__')
            elif _is_tuple_type(inner):
                cls_args = _attribute(inner, '__tuple_params__')
            else:
                cls_args = _attribute(inner, '__args__')
            if cls_args is _MISSING:
                return ()
            return cls_args

        for arg in _get_inner_args(cls):
            tree_args.append(_replace_arg(arg, tvars, args))

        for ocls in orig_chain:
            new_tree_args = []
            for arg in _get_inner_args(ocls):
                new_tree_args.append(_replace_arg(arg, _get_parameters(ocls), tree_args))
            tree_args = new_tree_args

        return tree_args

    def _generic_subs_tree(tp, tvars=None, args=None):
        if _attribute(tp, '__origin__') is _MISSING:
            return tp
        return (_gorg(tp),) + tuple(_subs_tree(tp, tvars, args))

    def _tuple_subs_tree(tp, tvars=None, args=None):
        if tp is Tuple:
            return Tuple
        return (Tuple,) + tuple(_subs_tree(tp, tvars, args))

    def _remove_dups_flatten(parameters):
        params = []
        for p in parameters:
            if isinstance(p, _UnionAlias):
                params.extend(getattr(p, '__union_params__', ()) or ())
            elif isinstance(p, tuple) and p and p[0] is Union:
                params.extend(p[1:])
            else:
                params.append(p)

        deduped = []
        for param in params:
            if param not in deduped:
                deduped.append(param)
        return tuple(deduped)

    def _union_subs_tree(tp, tvars=None, args=None):
        if tp is Union:
            return Union
        tree_args = _remove_dups_flatten(_subs_tree(tp, tvars, args))
        if len(tree_args) == 1:
            return tree_args[0]
        return (Union,) + tree_args

    def _eval_args(args):
        res = []
        for arg in args:
            if not isinstance(arg, tuple):
                res.append(arg)
            elif _is_callable_type(arg[0]):
                callable_args = _eval_args(arg[1:])
                if len(arg) == 2:
                    res.append(Callable[[], callable_args[0]])
                elif arg[1] is Ellipsis:
                    res.append(Callable[..., callable_args[1]])
                else:
                    res.append(Callable[list(callable_args[:-1]), callable_args[-1]])
            else:
                res.append(type(arg[0]).__getitem__(arg[0], _eval_args(arg[1:])))
        return tuple(res)

    def _should_unflatten_callable_args(tp, args):
        if not args:
            return False
        if get_origin(tp) is not _CALLABLE_ORIGIN:
            return False
        if len(args) == 2 and isinstance(args[0], list):
            return False
        return args[0] is not Ellipsis

    def get_origin(tp):
        """Return the unsubscripted version of a typing type."""
        if _is_annotated_type(tp):
            return Annotated

        if _is_final_type(tp):
            return Final

        if _is_literal_type(tp):
            return Literal

        origin = _attribute(tp, '__origin__')
        if origin is not _MISSING:
            return _normalize_origin(origin)

        extra = _attribute(tp, '__extra__')
        if extra is not _MISSING:
            return _normalize_origin(extra)

        if tp is Generic:
            return Generic

        if _is_union_type(tp):
            return None if tp is Union else Union

        if _is_tuple_type(tp):
            return tuple

        if _is_callable_type(tp):
            return _CALLABLE_ORIGIN

        return None

    def get_args(tp):
        """Return the fully substituted type arguments for a typing type."""
        if _is_annotated_type(tp):
            annotated_args = _attribute(tp, '__args__')
            if annotated_args is _MISSING:
                annotated_origin = tp.__origin__
            else:
                annotated_origin = annotated_args[0]
            return (annotated_origin,) + tuple(tp.__metadata__)

        if _is_literal_type(tp):
            values = _attribute(tp, '__values__')
            if values is not _MISSING:
                return tuple(values)

        if _is_final_type(tp):
            subtype = _attribute(tp, '__type__')
            if subtype is not _MISSING:
                return (subtype,)

        args = _attribute(tp, '__args__')
        if args is not _MISSING:
            res = tuple(args)
            params = _get_parameters(tp)
            if tp in _ORIGIN_MAP and params and res == params:
                return ()
            if _should_unflatten_callable_args(tp, res):
                return (list(res[:-1]), res[-1])
            return res

        try:
            tree = tp._subs_tree()
        except AttributeError:
            if _is_union_type(tp):
                tree = _union_subs_tree(tp)
            elif _is_tuple_type(tp):
                tree = _tuple_subs_tree(tp)
            elif _is_generic_type(tp):
                tree = _generic_subs_tree(tp)
            else:
                tree = None

        if isinstance(tree, tuple) and len(tree) > 1:
            res = _eval_args(tree[1:])
            if _should_unflatten_callable_args(tp, res):
                return (list(res[:-1]), res[-1])
            return res

        if _is_union_type(tp):
            params = _attribute(tp, '__union_params__')
            if params is not _MISSING:
                return tuple(params)
            return ()

        if _is_tuple_type(tp):
            params = _attribute(tp, '__tuple_params__')
            if params is not _MISSING:
                return tuple(params)
            return ()

        return ()
